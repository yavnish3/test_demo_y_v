"""3D jaanwaron ki kahaniyan. Saaf comedy, aakhir mein palta. Dhancha: teend_play.py ke upar likha hai."""

BANK = [
    {"title": "बिल्ली की डाइट का सच 😹 #shorts", "cast": ["billi", "lomdi", "ullu"],
     "tags": ["funny cat", "billi", "cartoon", "3d animation", "comedy", "hindi cartoon", "kids"],
     "scenes": [
         {"place": "sheher", "light": "subah", "on": {"billi": (-.36, 0, 20), "lomdi": (.40, 0, -40)}, "beats": [
             dict(who="billi", say="आज से मैं डाइट पर हूँ! सिर्फ़ सलाद!", emo="proud", cam="close:billi", face={"billi": "cam"}, hold={"billi": "salad"}, sfx="ding"),
             dict(who="lomdi", say="तू और डाइट? कल दो किलो पनीर किसने खाया?", emo="sarcastic", cam="two:billi,lomdi", face={"lomdi": "billi", "billi": "lomdi"}),
             dict(who="billi", say="खाया नहीं था... चखा था!", emo="scared", cam="close:billi", mark={"billi": "!"}, sfx="boing"),
             dict(who="lomdi", say="दो किलो चखा?", emo="shock", cam="close:lomdi"),
             dict(who="billi", say="ध्यान से चखा था!", emo="proud", cam="two:billi,lomdi", face={"billi": "cam"}, sfx=[("rimshot", 1.2, .8)], wait=.7)]},
         {"place": "rasoi", "light": "raat", "on": {"billi": (-1.7, .15, 70), "ullu": (1.42, -1.05, -10, 1.55)}, "set": {"fridge": 0, "khana": 1}, "beats": [
             dict(who="billi", say="सब सो गए... बस एक छोटा टुकड़ा।", emo="sneaky", cam="with:billi", act={"billi": ("walk", .55, .0)}, sync=1),
             dict(cam="on:billi", face={"billi": 40}, set={"fridge": 1}, set_at=.15, sfx=[("ding", .3, .5), ("sparkle", .5, .6)], wait=1.0),
             dict(who="ullu", say="रात के बारह बजे... सलाद ढूँढ रही हो?", emo="sarcastic", cam="low:ullu", face={"ullu": "cam"}),
             dict(act={"billi": "jump"}, face={"billi": "cam"}, mark={"billi": "!"}, cam="close:billi", sfx="vineboom", wait=.7),
             dict(who="billi", say="मैं तो... फ्रिज की लाइट चेक कर रही थी!", emo="scared", cam="close:billi", hold={"billi": "cheese"}),
             dict(who="ullu", say="लाइट पनीर खाकर चेक होती है?", emo="sarcastic", cam="on:billi,ullu", face={"billi": "ullu"}),
             dict(at={"lomdi": (-1.9, .25, 80)}, act={"lomdi": ("run", -.17, .2)}, hold={"lomdi": "burger"}, cam="on:billi,lomdi", face={"billi": -50}, wait=.05),
             dict(who="lomdi", say="पकड़ लिया! मैं इसकी जासूसी कर रही थी!", emo="excited", face={"lomdi": "cam"}, cam="on:billi,lomdi"),
             dict(who="ullu", say="बर्गर लेकर?", emo="sarcastic", cam="low:ullu"),
             dict(cam="on:billi,lomdi", face={"lomdi": "billi", "billi": "lomdi"}, mark={"lomdi": "!"}, sfx="scratch", wait=.9)]},
         {"place": "rasoi", "light": "ghar", "on": {"billi": (.02, .1, 40), "lomdi": (.74, .1, 20), "ullu": (-.68, .15, 30)}, "set": {"fridge": 0, "khana": 0}, "beats": [
             dict(cam="on:billi,lomdi", set={"fridge": 1}, set_at=.1, face={"billi": 45, "lomdi": 30}, sfx=[("ding", .2, .5)], wait=.75),
             dict(who="billi", say="फ्रिज खाली! किसने खाया सब?", emo="shock", mark={"billi": "!", "lomdi": "?"}, cam="on:billi,lomdi", face={"billi": "cam", "lomdi": "billi"}, sfx="vineboom"),
             dict(who="ullu", say="मैं तो पहरेदार हूँ...", emo="proud", cam="close:ullu", face={"ullu": "cam"}, hold={"ullu": "burger"}),
             dict(who="ullu", say="और पहरे में भूख बहुत लगती है!", emo="funny", cam="close:ullu", sfx=[("gulp", 1.6, .8)]),
             dict(act={"billi": "death", "lomdi": "hit"}, face={"ullu": 60}, cam="wide", sfx=[("trombone", .1, .8)], wait=1.5)]},
     ]},
]
