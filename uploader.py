"""
Google Drive folder -> YouTube Shorts auto uploader.

Drive folder mein:
  - videos (kisi bhi subfolder mein)
  - ek CSV (default: all_shorts_data.csv) jisme Unique ID, File Name, Title, Description

Commands:
  python uploader.py auth                 # ek baar: Google login (YouTube + Drive same account) -> token.json
  python uploader.py auth youtube         # alag accounts hon toh: YouTube channel wala login -> token.json
  python uploader.py auth drive           #                        Drive folder wala login   -> token_drive.json
  python uploader.py auth youtube2        # doosra YouTube channel (optional)                -> token_2.json
  python uploader.py status               # kitne upload hue / baaki hain
  python uploader.py upload --count 3     # agle 3 pending videos upload
  python uploader.py upload --dry-run     # sirf dikhao kya upload hoga

Kya upload ho chuka hai, ye YouTube channel se hi pata chalta hai: har video pe uski ID (VID0001)
tag ke roop mein lagti hai, aur channel pe same title wala video ho toh bhi skip hota hai.
Kuch IDs ko zabardasti skip karna ho toh:  SKIP_IDS="VID0001-VID0010,VID0042"

Settings environment variables se aati hain (GitHub Secrets / Variables), ya local files se.
"""
import argparse
import csv
import io
import json
import os
import re
import sys
import tempfile
import time
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload, MediaIoBaseDownload

ROOT = Path(__file__).resolve().parent

# Note: YouTube scopes ke saath drive.file allowed nahi hai (Error 400), isliye sirf ye do
YT_SCOPE = "https://www.googleapis.com/auth/youtube"            # upload + playlist + channel ke videos dekhna
DRIVE_SCOPE = "https://www.googleapis.com/auth/drive.readonly"  # Drive se video + CSV padhna
DRIVE_WRITE_SCOPE = "https://www.googleapis.com/auth/drive"     # upload ke baad video Trash karna (alag drive login)
SCOPES = [YT_SCOPE, DRIVE_SCOPE]

# ─────────────── settings ───────────────
DRIVE_FOLDER_ID = os.environ.get("DRIVE_FOLDER_ID", "").strip()
VIDEO_PRIVACY = os.environ.get("VIDEO_PRIVACY", "public").strip() or "public"   # private / unlisted / public
PLAYLIST_TITLE = os.environ.get("PLAYLIST_TITLE", "AI Shorts").strip()               # khaali = playlist nahi
CATEGORY_ID = os.environ.get("CATEGORY_ID", "22").strip() or "22"                     # 22 People & Blogs, 23 Comedy
MADE_FOR_KIDS = os.environ.get("MADE_FOR_KIDS", "false").strip().lower() == "true"
ID_COLUMN = os.environ.get("ID_COLUMN", "Unique ID")
FILE_COLUMN = os.environ.get("FILE_COLUMN", "File Name")
TITLE_COLUMN = os.environ.get("TITLE_COLUMN", "Title")
DESC_COLUMN = os.environ.get("DESC_COLUMN", "Description")
CSV_NAME = os.environ.get("CSV_NAME", "").strip()      # khaali = all_shorts_data.csv ya akeli CSV
DEFAULT_CSV = "all_shorts_data.csv"
SKIP_IDS = os.environ.get("SKIP_IDS", "").strip()
# upload ho chuka video Drive se hata do (DELETE_PERMANENT=true -> hamesha ke liye, false -> Trash)
DELETE_AFTER_UPLOAD = os.environ.get("DELETE_AFTER_UPLOAD", "true").strip().lower() == "true"
VIDEO_EXT = {".mp4", ".mov", ".m4v", ".webm", ".mkv"}

FOLDER_MIME = "application/vnd.google-apps.folder"
SHEET_MIME = "application/vnd.google-apps.spreadsheet"


def die(msg):
    print(f"❌ {msg}")
    sys.exit(1)


ST_PREFIX = os.environ.get("STICKMAN_PREFIX", "ST").upper()


GEN_PREFIXES = ("ST", "SIM")       # apne aap bane videos (stickman, simulation) — purani VID line mein kabhi nahi


def is_stickman(vid_id):
    """Is loop ki 'generated' line (ST ya SIM — STICKMAN_PREFIX env se)."""
    return bool(re.fullmatch(rf"{ST_PREFIX}\d+", vid_id))


def is_generated(vid_id):
    return any(re.fullmatch(rf"{p}\d+", vid_id) for p in GEN_PREFIXES)


def norm_id(value):
    """'1', '0001', '1.0' -> '0001';  'vid0001 ' -> 'VID0001'"""
    s = str(value).strip()
    if re.fullmatch(r"\d+(\.0+)?", s):
        return str(int(float(s))).zfill(4)
    return s.upper()


def natural_key(x):
    return [int(p) if p.isdigit() else p for p in re.split(r"(\d+)", x)]


def expand_ids(spec):
    """'VID0001-VID0066,VID0070' ya '1-66' -> list of IDs"""
    out = []
    for part in spec.split(","):
        part = part.strip()
        m = re.fullmatch(r"([A-Za-z_]*)(\d+)\s*-\s*([A-Za-z_]*)(\d+)", part)
        if m:
            prefix, a, _, b = m.groups()
            width = len(a) if prefix else 4
            out += [norm_id(f"{prefix}{str(i).zfill(width)}") for i in range(int(a), int(b) + 1)]
        elif part:
            out.append(norm_id(part))
    return out


# ─────────────── auth ───────────────
def client_config():
    env = os.environ.get("GOOGLE_CLIENT_SECRET")
    if env:
        return json.loads(env)
    path = ROOT / "client_secret.json"
    if not path.exists():
        die("client_secret.json nahi mila (ya GOOGLE_CLIENT_SECRET env set karo)")
    return json.loads(path.read_text())


def _load(env_name, filename):
    env = os.environ.get(env_name)
    if env:
        return Credentials.from_authorized_user_info(json.loads(env))
    if (ROOT / filename).exists():
        return Credentials.from_authorized_user_file(str(ROOT / filename))
    return None


CHANNEL_TOKENS = {"youtube": ("GOOGLE_TOKEN", "token.json"), "youtube2": ("GOOGLE_TOKEN_2", "token_2.json")}


def has_token(kind):
    env, fname = CHANNEL_TOKENS[kind]
    return bool(os.environ.get(env, "").strip()) or (ROOT / fname).exists()


def credentials(kind="youtube"):
    """kind='youtube'  -> GOOGLE_TOKEN / token.json        (channel 1)
       kind='youtube2' -> GOOGLE_TOKEN_2 / token_2.json    (channel 2, optional)
       kind='drive'    -> GOOGLE_DRIVE_TOKEN / token_drive.json (na ho toh channel 1 wala token)"""
    if kind == "drive":
        creds = _load("GOOGLE_DRIVE_TOKEN", "token_drive.json") or _load(*CHANNEL_TOKENS["youtube"])
    else:
        creds = _load(*CHANNEL_TOKENS[kind])
    if not creds:
        die("Token nahi mila. Pehle apne computer pe chalao: python uploader.py auth")
    if not creds.valid:
        if creds.refresh_token:
            creds.refresh(Request())
        else:
            die(f"Token expire ho gaya. Dobara chalao: python uploader.py auth {kind}")
    return creds


def cmd_auth(args):
    scopes, fname, secret = {
        "both": (SCOPES, "token.json", "GOOGLE_TOKEN"),
        "youtube": ([YT_SCOPE], "token.json", "GOOGLE_TOKEN"),
        "drive": ([DRIVE_WRITE_SCOPE], "token_drive.json", "GOOGLE_DRIVE_TOKEN"),
        "youtube2": ([YT_SCOPE], "token_2.json", "GOOGLE_TOKEN_2"),
    }[args.which]
    print(f"🔐 Login: {args.which}  →  browser mein sahi account chuno")
    flow = InstalledAppFlow.from_client_config(client_config(), scopes)
    creds = flow.run_local_server(port=0, access_type="offline", prompt="consent select_account")
    out = ROOT / fname
    out.write_text(creds.to_json())
    os.chmod(out, 0o600)
    print(f"✅ Login ho gaya, {fname} ban gaya (ise kabhi git mein commit mat karna).")
    print(f"   GitHub secret:  gh secret set {secret} < {fname}")


# ─────────────── drive ───────────────
class Drive:
    def __init__(self, creds):
        self.api = build("drive", "v3", credentials=creds, cache_discovery=False)

    def children(self, folder_id):
        items, token = [], None
        while True:
            res = self.api.files().list(
                q=f"'{folder_id}' in parents and trashed = false",
                fields="nextPageToken, files(id, name, mimeType, size)",
                pageSize=1000, pageToken=token,
                supportsAllDrives=True, includeItemsFromAllDrives=True,
            ).execute()
            items += res.get("files", [])
            token = res.get("nextPageToken")
            if not token:
                return items

    def walk(self, folder_id):
        for f in self.children(folder_id):
            if f["mimeType"] == FOLDER_MIME:
                yield from self.walk(f["id"])
            else:
                yield f

    def read_bytes(self, file_id, export_mime=None):
        if export_mime:
            req = self.api.files().export_media(fileId=file_id, mimeType=export_mime)
        else:
            req = self.api.files().get_media(fileId=file_id, supportsAllDrives=True)
        buf = io.BytesIO()
        dl = MediaIoBaseDownload(buf, req, chunksize=32 * 1024 * 1024)
        done = False
        while not done:
            _, done = dl.next_chunk()
        return buf.getvalue()

    def trash(self, file_id):
        """Upload ho chuka video hatao. DELETE_PERMANENT=true (default): hamesha ke liye; false: sirf Trash."""
        if os.environ.get("DELETE_PERMANENT", "true").strip().lower() == "true":
            self.api.files().delete(fileId=file_id, supportsAllDrives=True).execute()
        else:
            self.api.files().update(fileId=file_id, body={"trashed": True}, supportsAllDrives=True).execute()

    def download(self, file_id, dest):
        req = self.api.files().get_media(fileId=file_id, supportsAllDrives=True)
        with open(dest, "wb") as fh:
            dl = MediaIoBaseDownload(fh, req, chunksize=32 * 1024 * 1024)
            done = False
            while not done:
                _, done = dl.next_chunk()


# ─────────────── data: CSV + videos ───────────────
class Library:
    def __init__(self, drive):
        if not DRIVE_FOLDER_ID:
            die("DRIVE_FOLDER_ID set nahi hai")
        try:
            drive.api.files().get(fileId=DRIVE_FOLDER_ID, fields="id", supportsAllDrives=True).execute()
        except HttpError as e:
            if e.resp.status == 404:
                die("Drive folder is account ko nahi dikh raha. Folder wale account se login karo: "
                    "python uploader.py auth drive")
            raise
        self.drive = drive
        files = list(drive.walk(DRIVE_FOLDER_ID))

        # metadata CSV
        csvs = [f for f in files
                if f["name"].lower().endswith(".csv") or f["mimeType"] in ("text/csv", SHEET_MIME)]
        if CSV_NAME:
            csvs = [f for f in csvs if f["name"] == CSV_NAME]
        elif len(csvs) > 1 and any(f["name"] == DEFAULT_CSV for f in csvs):
            csvs = [f for f in csvs if f["name"] == DEFAULT_CSV]
        if not csvs:
            die("Drive folder mein metadata CSV nahi mili")
        if len(csvs) > 1:
            die(f"Ek se zyada CSV mili: {[f['name'] for f in csvs]} — CSV_NAME set karo")
        meta_file = csvs[0]
        self.meta_file = meta_file
        raw = drive.read_bytes(meta_file["id"], "text/csv" if meta_file["mimeType"] == SHEET_MIME else None)
        self.csv_bom = raw.startswith(b"\xef\xbb\xbf")
        rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))
        if rows and ID_COLUMN not in rows[0]:
            die(f"CSV mein '{ID_COLUMN}' column nahi hai. Columns: {list(rows[0].keys())}")
        self.meta = {}
        for r in rows:
            if str(r.get(ID_COLUMN, "")).strip():
                self.meta.setdefault(norm_id(r[ID_COLUMN]), r)

        # videos: pehle CSV ke "File Name" se exact match, warna naam ID se shuru ho
        vids = [f for f in files
                if Path(f["name"]).suffix.lower() in VIDEO_EXT or f["mimeType"].startswith("video/")]
        by_name = {f["name"].strip().lower(): f for f in vids}
        self.videos = {}
        for vid_id, r in self.meta.items():
            fname = str(r.get(FILE_COLUMN) or "").strip().lower()
            f = by_name.get(fname) if fname else None
            if not f:
                f = next((v for v in vids if self._id_of(v["name"]) == vid_id), None)
            if f:
                self.videos[vid_id] = f
        matched = {f["id"] for f in self.videos.values()}
        self.unmatched_files = sorted(f["name"] for f in vids if f["id"] not in matched)

    @staticmethod
    def _id_of(name):
        m = re.match(r"^([A-Za-z_]*\d+)", name)
        return norm_id(m.group(1)) if m else None

    def title_of(self, vid_id):
        return clean_title(self.meta[vid_id].get(TITLE_COLUMN, ""))

    def done_ids(self, yt_videos):
        """YouTube channel pe jo pehle se hai: ID tag se, ya same title se."""
        by_title = {}
        for vid_id in self.meta:
            by_title.setdefault(title_key(self.title_of(vid_id)), vid_id)
        done = set(expand_ids(SKIP_IDS)) if SKIP_IDS else set()
        for v in yt_videos:
            done |= {norm_id(t) for t in v["tags"]} & set(self.meta)
            if title_key(v["title"]) in by_title:
                done.add(by_title[title_key(v["title"])])
        return done

    def pending(self, done, queue="main"):
        """CSV ki row order mein. Jo video Drive pe nahi hai use chhodkar aage badhte hain;
        file aa jaye to agle run mein apni jagah (sabse pehle) wapas aa jaati hai.
        queue: "main" (VID...) ya "st" (stickman ST... — alag line, beech-beech mein jaati hai)"""
        out, gone = [], []
        for i in self.meta:                     # dict = CSV row order
            if queue == "st" and not is_stickman(i):
                continue
            if queue == "main" and is_generated(i):
                continue
            if i in done:
                continue
            if i not in self.videos:
                if queue == "main":                   # "st" = apne aap bani video hata di gayi (jaise kharab thi)
                    gone.append(i)
                continue
            out.append(i)
        if gone:
            print(f"⏭️  {len(gone)} video Drive pe nahi, chhodkar aage: {', '.join(gone[:5])}{' ...' if len(gone) > 5 else ''}")
        return out


# ─────────────── youtube ───────────────
def clean_title(t):
    t = re.sub(r"[<>]", "", " ".join(str(t).split()))
    return t[:100].rstrip() or "Shorts"


def title_key(t):
    return " ".join(str(t).lower().split())


def clean_desc(d, title):
    d = "" if d is None else str(d).strip()
    if d.lower() == "nan":
        d = ""
    d = re.sub(r"[<>]", "", d)
    if "#shorts" not in (d + " " + title).lower():
        d = (d + "\n\n#Shorts").strip()
    return d[:5000]


class YouTube:
    def __init__(self, creds):
        self.api = build("youtube", "v3", credentials=creds, cache_discovery=False)
        self.playlist_id = None
        ch = self.api.channels().list(part="snippet", mine=True).execute().get("items", [])
        if not ch:
            die("Is login pe YouTube channel nahi mila")
        self.channel_id, self.channel_name = ch[0]["id"], ch[0]["snippet"]["title"]

    def playlist(self):
        if not PLAYLIST_TITLE:
            return None
        if self.playlist_id:
            return self.playlist_id
        token = None
        while True:
            res = self.api.playlists().list(part="snippet", mine=True, maxResults=50, pageToken=token).execute()
            for it in res.get("items", []):
                if it["snippet"]["title"].strip().lower() == PLAYLIST_TITLE.lower():
                    self.playlist_id = it["id"]
                    return self.playlist_id
            token = res.get("nextPageToken")
            if not token:
                break
        res = self.api.playlists().insert(part="snippet,status", body={
            "snippet": {"title": PLAYLIST_TITLE},
            "status": {"privacyStatus": "public"},
        }).execute()
        self.playlist_id = res["id"]
        return self.playlist_id

    def channel_videos(self):
        """Channel ke saare uploads (private bhi): title + tags."""
        ch = self.api.channels().list(part="contentDetails", mine=True).execute().get("items", [])
        if not ch:
            die("Is Google account pe YouTube channel nahi mila")
        uploads = ch[0]["contentDetails"]["relatedPlaylists"]["uploads"]
        ids, token = [], None
        while True:
            try:
                res = self.api.playlistItems().list(part="contentDetails", playlistId=uploads,
                                                    maxResults=50, pageToken=token).execute()
            except HttpError as e:
                if e.resp.status == 404:   # naya channel, koi upload nahi
                    return []
                raise
            ids += [it["contentDetails"]["videoId"] for it in res.get("items", [])]
            token = res.get("nextPageToken")
            if not token:
                break
        out = []
        for k in range(0, len(ids), 50):
            res = self.api.videos().list(part="snippet", id=",".join(ids[k:k + 50])).execute()
            out += [{"title": v["snippet"]["title"], "tags": v["snippet"].get("tags", [])}
                    for v in res.get("items", [])]
        return out

    def upload(self, path, title, desc, vid_id, tags=None):
        body = {
            "snippet": {"title": title, "description": desc, "categoryId": CATEGORY_ID, "tags": tags or [vid_id]},
            "status": {"privacyStatus": VIDEO_PRIVACY, "selfDeclaredMadeForKids": MADE_FOR_KIDS},
        }
        media = MediaFileUpload(str(path), mimetype="video/*", chunksize=8 * 1024 * 1024, resumable=True)
        req = self.api.videos().insert(part="snippet,status", body=body, media_body=media)
        resp, retries = None, 0
        while resp is None:
            try:
                status, resp = req.next_chunk()
                if status:
                    print(f"   ⬆️  {int(status.progress() * 100)}%", flush=True)
            except HttpError as e:
                if e.resp.status in (500, 502, 503, 504) and retries < 5:
                    retries += 1
                    time.sleep(2 ** retries)
                    continue
                raise
        return resp["id"]

    def add_to_playlist(self, video_id):
        pid = self.playlist()
        if not pid:
            return ""
        self.api.playlistItems().insert(part="snippet", body={
            "snippet": {"playlistId": pid, "resourceId": {"kind": "youtube#video", "videoId": video_id}}
        }).execute()
        return "ADDED"


def is_quota_error(e):
    return isinstance(e, HttpError) and e.resp.status == 403 and (
        b"quotaExceeded" in e.content or b"uploadLimitExceeded" in e.content)


# ─────────────── commands ───────────────
def load_channels(lib):
    """Har channel ke liye: YouTube client, done IDs, baaki ginti."""
    out = []
    allowed = {x.strip() for x in os.environ.get("UPLOAD_CHANNELS", "1,2").split(",") if x.strip()}
    for n, kind in (("1", "youtube"), ("2", "youtube2")):
        if n not in allowed or not has_token(kind):     # har loop apne channel pe (duplicate upload nahi)
            continue
        yt = YouTube(credentials(kind))
        if any(c["yt"].channel_id == yt.channel_id for c in out):
            die("Dono tokens ek hi channel ke hain — doosra login doosre channel se karo: python uploader.py auth youtube2")
        done = lib.done_ids(yt.channel_videos())
        out.append({"n": n, "yt": yt, "done": done, "left": sum(1 for i in lib.meta if i not in done),
                    "pending": lib.pending(done), "pending_st": lib.pending(done, "st")})
    return out


def cmd_status(_args):
    lib = Library(Drive(credentials("drive")))
    no_meta = lib.unmatched_files
    channels = load_channels(lib)
    done_all = set.intersection(*(c["done"] for c in channels)) if channels else set()
    no_video = sorted(set(lib.meta) - set(lib.videos) - done_all)
    print(f"📄 CSV rows: {len(lib.meta)}   🎬 Drive pe videos: {len(lib.videos)}")
    for c in channels:
        nxt = c["pending"][0] if c["pending"] else "-"
        nst = c["pending_st"][0] if c["pending_st"] else "-"
        print(f"📺 Channel {c['n']} ({c['yt'].channel_name}): ✅ {len(c['done'])} uploaded  ⏳ {c['left']} baaki  "
              f"→ agla {nxt}, stickman {nst}")
    ready = sorted(i for i in done_all if i in lib.videos)
    if ready:
        print(f"🗑️  Sab channels pe ho chuke, par Drive pe abhi bhi: {len(ready)} ({ready[0]}…{ready[-1]})")
    if no_video:
        print(f"⚠️  CSV mein hai, video nahi: {', '.join(no_video[:20])}{' ...' if len(no_video) > 20 else ''}")
    if no_meta:
        print(f"⚠️  Drive mein video hai, CSV row nahi: {', '.join(no_meta[:20])}{' ...' if len(no_meta) > 20 else ''}")


def set_output(name, value):
    """GitHub Actions ko batao (loop ke liye)."""
    path = os.environ.get("GITHUB_OUTPUT")
    if path:
        with open(path, "a") as fh:
            fh.write(f"{name}={value}\n")


def trash_done(lib, channels):
    """Jo video SAARE channels pe upload ho chuka hai, use Drive se Trash mein bhejo.
    SKIP_IDS wale kabhi delete nahi hote (wo sirf skip hain, upload nahi)."""
    if not channels:
        return
    skip = set(expand_ids(SKIP_IDS)) if SKIP_IDS else set()
    done_all = set.intersection(*(c["done"] for c in channels)) - skip
    ids = [i for i in lib.meta if i in done_all and i in lib.videos]
    for i in ids:
        f = lib.videos[i]
        try:
            lib.drive.trash(f["id"])
        except HttpError as e:
            if e.resp.status in (401, 403):
                print(f"   ⚠️  Drive se delete ki permission nahi ({e.resp.status}). "
                      "Drive login dobara karo: python uploader.py auth drive  (aur GOOGLE_DRIVE_TOKEN secret update)")
                return
            print(f"   ⚠️  {i} delete nahi hua: {e}")
            continue
        del lib.videos[i]
        print(f"   🗑️  {i} Drive se delete ({f['name']})")


def cmd_cleanup(_args):
    lib = Library(Drive(credentials("drive")))
    trash_done(lib, load_channels(lib))


ST_TAGS = ["shorts", "stickman", "stickman animation", "hindi comedy", "funny shorts", "desi comedy", "comedy",
           "funny", "relatable", "viral shorts", "trending", "animation", "cartoon", "hindi", "indian comedy",
           "funny video", "comedy shorts", "cartoon comedy", "hindi cartoon", "ytshorts"]


def make_tags(vid_id, row, desc):
    """YouTube tags: pehla tag hamesha ID (tracking ke liye), phir CSV 'Tags', description ke #hashtags,
    aur stickman videos ke liye default tags. YouTube limit ~500 akshar."""
    tags = [vid_id]
    tags += [t.strip() for t in str(row.get("Tags") or "").split(",")]
    tags += re.findall(r"#([\w\u0900-\u097F]+)", str(desc or ""))
    if re.match(r"ST\d", vid_id):                 # sirf stickman (ST...) — SIM pe comedy tags nahi
        tags += ST_TAGS
    out, seen, total = [], set(), 0
    for t in tags:
        t = re.sub(r"[<>,\"]", "", str(t)).strip()[:60]
        if not t or t.lower() in seen:
            continue
        cost = len(t) + (2 if " " in t else 0) + 1
        if total + cost > 480:
            break
        seen.add(t.lower())
        out.append(t)
        total += cost
    return out


def upload_one(lib, yt, i):
    """Ek video Drive se download karke ek channel pe upload. Return: 'ok' / 'fail' / 'quota'."""
    row, vfile = lib.meta[i], lib.videos[i]
    title = lib.title_of(i)
    desc = clean_desc(row.get(DESC_COLUMN), title)
    print(f"\n🎬 {i} → {yt.channel_name}  ({vfile['name']})")
    with tempfile.TemporaryDirectory() as tmp:
        local = Path(tmp) / f"video{Path(vfile['name']).suffix or '.mp4'}"
        try:
            print("   ⬇️  Drive se download...")
            lib.drive.download(vfile["id"], local)
            video_id = yt.upload(local, title, desc, i, tags=make_tags(i, row, desc))
        except Exception as e:  # noqa: BLE001
            if is_quota_error(e):
                print("   ⛔ YouTube quota/limit khatam — agle run mein phir try hoga")
                return "quota"
            print(f"   ❌ Fail: {e}")
            return "fail"
    try:
        yt.add_to_playlist(video_id)
    except HttpError as e:
        print(f"   ⚠️  Playlist mein add nahi hua: {e}")
    print(f"   ✅ Uploaded: https://youtu.be/{video_id}")
    return "ok"


def cmd_upload(args):
    """Har run mein HAR channel pe `count` video (CSV order mein, har channel apni progress se)."""
    lib = Library(Drive(credentials("drive")))
    channels = load_channels(lib)
    if not channels:
        die("Koi YouTube token nahi mila. Chalao: python uploader.py auth youtube")
    print(f"privacy: {VIDEO_PRIVACY}, kids: {MADE_FOR_KIDS}")
    total_left, failed = 0, 0
    for c in channels:
        yt = c["yt"]
        # sirf wahi line gino jo is loop mein upload hoti hai (VID loop / stickman loop alag)
        left = sum(1 for i in lib.meta if i not in c["done"]
                   and ((is_stickman(i) and args.st_count > 0) or (not is_generated(i) and args.count > 0)))
        todo = c["pending_st"][: args.st_count] + c["pending"][: args.count]
        print(f"\n📺 Channel {c['n']} ({yt.channel_name}): {len(c['done'])} uploaded, {left} baaki  →  is run mein {len(todo)}")
        if not todo:
            print("   🎉 Is channel pe sab ho gaya" if left == 0 else "   ⏸️  Abhi upload karne layak video nahi")
        for i in todo:
            if args.dry_run:
                print(f"   {i}  {lib.videos[i]['name']}  →  {lib.title_of(i)}")
                continue
            res = upload_one(lib, yt, i)
            if res == "ok":
                c["done"].add(i)
                left -= 1
                time.sleep(3)
            elif res == "fail":
                failed += 1
            else:          # quota: is channel pe aage try karna bekaar
                break
        total_left += left
    if args.dry_run:
        return
    # stickman auto-video chalu ho toh loop kabhi na ruke (har run nayi video banti hai)
    keep_going = os.environ.get("STICKMAN_AUTO", "").strip().lower() == "true"
    set_output("remaining", max(total_left, 1) if keep_going else total_left)
    print(f"\n📊 Ab baaki (sab channels): {total_left}")
    if DELETE_AFTER_UPLOAD:
        trash_done(lib, channels)
    if failed:
        sys.exit(f"❌ {failed} video fail hue")


def main():
    ap = argparse.ArgumentParser(description="Drive -> YouTube Shorts uploader")
    sub = ap.add_subparsers(dest="cmd", required=True)
    au = sub.add_parser("auth", help="Google login (local, ek baar)")
    au.add_argument("which", nargs="?", choices=["both", "youtube", "drive", "youtube2"], default="both")
    au.set_defaults(fn=cmd_auth)
    sub.add_parser("status", help="kitne baaki hain").set_defaults(fn=cmd_status)
    sub.add_parser("cleanup", help="sab channels pe ho chuke videos Drive se Trash karo").set_defaults(fn=cmd_cleanup)
    up = sub.add_parser("upload", help="pending videos upload karo")
    up.add_argument("--count", type=int, default=int(os.environ.get("DAILY_COUNT", "3") or 3))
    up.add_argument("--st-count", type=int, default=int(os.environ.get("ST_COUNT", "1") or 1),
                    help="har channel pe kitni stickman (ST...) videos")
    up.add_argument("--dry-run", action="store_true")
    up.set_defaults(fn=cmd_upload)
    args = ap.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
