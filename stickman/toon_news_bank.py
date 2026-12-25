"""Bakwaas Bulletin (naye cartoon roop mein): har video mein EK khabar, poori hansi wali kahani.
KH = Khabrilal (anchor, hamesha studio mein), CH = Chutki (reporter). Nayi kahani: N(...) ek aur jodo."""
from toon_bank import A, M, S, T

KH, CH = "खबरीलाल", "चुटकी"
MIC = "microphone"


def st(say, ex="proud", pose="pointup", do="none", emo="news", who=(), **kw):
    """studio mein Khabrilal bolta hai"""
    fx = {k: kw.pop(k) for k in ("think", "aura", "meter") if k in kw}
    return S("studio", "night", KH, say, emo, [A(KH, ex, pose, do, **fx), *who], **kw)


def ch(place, time, say, *who, ex="happy", emo="excited", do="none", **kw):
    """Chutki mauke se"""
    return S(place, time, CH, say, emo, [A(CH, ex, "tray", do, prop=MIC), *who], **kw)


def N(title, en, headline, spot, cast, end, shots, voice=None, hair=None):
    c = {KH: dict(type="man", role="anchor"), CH: dict(type="woman", role="reporter")}
    for n, v in cast.items():
        t, _, r = v.partition(":")
        c[n] = dict(type=t, role=r)
    return dict(title=title, en=en, headline=headline, spot=spot, cast=c, end=end, shots=shots, voice=voice or {}, hair=hair or {}, hook=["बकवास बुलेटिन", "खबर कम, बकवास ज़्यादा!"],
                tags=["comedy news", "funny news hindi", "hindi comedy", "cartoon", "bakwaas bulletin"])


NEWS = [
    N("समोसे से आलू ग़ायब! आलू ने बताई वजह 🥔😂", "Potato Goes On Strike", "समोसे से आलू लापता!", "नुक्कड़ की दुकान", {"ग्राहक": "man", "आलू": "boy", "मम्मी": "woman", "बंटी": "boy"}, "आलू बिना जी पाओगे?", [
        st("देश में हड़कंप! एक समोसे के अंदर से आलू ग़ायब!", "shock", "shock", think="dumpling"),
        ch("street", "day", "मैं मौक़े पर हूँ! यहाँ सन्नाटा है, और चटनी सदमे में है!"),
        S("street", "day", "ग्राहक", "मैंने बड़ा सा कौर लिया, अंदर सिर्फ़ हवा थी! दस रुपये की हवा!", "angry", [A("ग्राहक", "angry", "tray", "shake", prop="dumpling")], then=T("trombone", ex={"ग्राहक": "scared"})),
        ch("park", "day", "मिल गया! आलू जी, आप समोसे में क्यों नहीं थे?", A("आलू", "bored", "hips", head="potato")),
        S("park", "day", "आलू", "थक गया हूँ मैं! समोसे में मैं, पराठे में मैं, बिरयानी में भी मैं!", "angry", [A(CH, "shock", "tray", prop=MIC), A("आलू", "angry", "shrug", "shake", head="potato")]),
        S("park", "day", "आलू", "भिंडी को देखो! सिर्फ़ मंगलवार को काम करती है!", "sarcastic", [A("आलू", "angry", "point", head="potato")], then=T("rimshot")),
        st("आलू हड़ताल पर! अब घर-घर में क्या पकेगा?", "scared", "cheeks"),
        S("kitchen", "evening", "मम्मी", "क्या पकेगा? आज से रोज़ लौकी!", "happy", [A("बंटी", "shock", "stand"), A("मम्मी", "proud", "tray", prop="cucumber")], then=T("vineboom", "लौकी!", ex={"बंटी": "scream"}, pose={"बंटी": "shock"}, do={"बंटी": "fall"})),
        S("park", "evening", "बंटी", "आलू अंकल, वापस आ जाओ! हम सब माफ़ी माँगते हैं!", "sad", [A("बंटी", "scared", "chest", "bow", clones=4), A("आलू", "proud", "hips", head="potato")]),
        S("park", "evening", "आलू", "ठीक है! पर आज से मुझे आलू नहीं, सर बोलना!", "proud", [A("बंटी", "happy", "wave"), A("आलू", "proud", "pointup", head="potato", aura="gold")], then=T("fanfare")),
        st("तो ताज़ा ख़बर! मेरे घर में गरमा-गरम सर के पराठे बने हैं, मैं चला!", "happy", "stretch", "jump", emo="excited", then=T("rimshot", do={KH: "exit"})),
    ], {"आलू": "kid_m"}),
    N("चोर ख़ुद लौटा गया कुत्ता! वजह सुनकर हँसी नहीं रुकेगी 🐶😂", "Thief Returns the Dog", "चोर ने कुत्ता वापस किया!", "शर्मा जी का घर", {"शेरू": "man", "शर्मा जी": "man", "चोर": "man"}, "आपका कुत्ता क्या करता?", [
        st("सनसनी! एक चोर घर में घुसा, और रोता हुआ बाहर निकला!", "shock", "shock"),
        ch("living", "day", "शर्मा जी, चोर आया तो आपका कुत्ता क्या कर रहा था?", A("शर्मा जी", "angry", "hips")),
        S("living", "day", "शर्मा जी", "कर क्या रहा था? चोर को पूरा घर घुमा रहा था!", "angry", [A("शेरू", "sweet", "wave", head="dog face"), A("शर्मा जी", "angry", "point")], then=T("trombone")),
        S("living", "day", "शेरू", "उसने मेरा पेट सहलाया! आपने आख़िरी बार कब सहलाया था?", "sarcastic", [A("शेरू", "proud", "hips", head="dog face"), A("शर्मा जी", "shock", "stand")], then=T("rimshot", ex={"शर्मा जी": "scared"})),
        S("street", "night", "शेरू", "तिजोरी का रास्ता मैंने दिखाया, और ख़ुद भी साथ चला गया!", "proud", [A("चोर", "smirk", "tray", "sneak", prop="money bag"), A("शेरू", "happy", "wave", "dance", head="dog face")]),
        st("कुत्ता चोर के साथ फ़रार! पर तीन दिन बाद, चोर ख़ुद थाने पहुँचा!", "scared", "cheeks"),
        S("police", "day", "चोर", "साहब, मुझे बचा लो! ये मुझे सोने नहीं देता!", "sad", [A("चोर", "scream", "cheeks", "shake"), A("शेरू", "happy", "hips", head="dog face")], card="तीन दिन बाद"),
        S("bedroom", "night", "चोर", "रात तीन बजे गेंद लाता है! मेरा तकिया खा गया! मेरी चप्पल भी!", "scared", [A("चोर", "scared", "cheeks"), A("शेरू", "happy", "stretch", "jump", head="dog face", think="tennis")]),
        S("living", "evening", "चोर", "अपना कुत्ता लो, अपना पैसा लो, और ये मेरी तरफ़ से टीवी भी रख लो!", "sad", [A("चोर", "scared", "tray", prop="television"), A("शर्मा जी", "shock", "cheeks")], then=T("vineboom", ex={"शर्मा जी": "happy"})),
        S("living", "evening", "शेरू", "मालिक, अगले हफ़्ते फ़्रिज वाले चोर को बुलाऊँ?", "sneaky", [A("शेरू", "smirk", "pointup", head="dog face", aura="gold"), A("शर्मा जी", "think", "chin")], then=T("fanfare", ex={"शर्मा जी": "smirk"})),
        st("कमाल का धंधा है! मैं भी एक कुत्ता पाल रहा हूँ!", "smirk", "chin", emo="funny", then=T("rimshot")),
    ], {"शेरू": "kid_m", "चोर": "old_m"}),
    N("मच्छर का पहला इंटरव्यू: आप ताली क्यों बजाते हो? 🦟😂", "Mosquito Gives an Interview", "मच्छर ने तोड़ी चुप्पी!", "गुप्ता जी का बेडरूम", {"मच्छर": "boy", "गुप्ता जी": "man"}, "आपके घर कितने गायक हैं?", [
        st("बड़ी ख़बर! एक आदमी ने रात भर में ख़ुद को सैंतालीस थप्पड़ मारे!", "shock", "shock", meter=M("थप्पड़", 0, 47), then=T("ding")),
        ch("bedroom", "night", "गुप्ता जी, आप ख़ुद को क्यों मार रहे थे?", A("गुप्ता जी", "sleepy", "stand")),
        S("bedroom", "night", "गुप्ता जी", "मच्छर कान पर बैठता है! मैं मारता हूँ, वो उड़ जाता है, कान रह जाता है!", "angry", [A("गुप्ता जी", "angry", "cheeks", "shake", think="mosquito")], then=T("splat", ex={"गुप्ता जी": "scared"})),
        ch("bedroom", "night", "और अब पहली बार, हमारे साथ हैं ख़ुद मच्छर जी!", A("मच्छर", "proud", "wave", "float", head="mosquito", size=.7)),
        S("bedroom", "night", "मच्छर", "देखिए, मैं एक कलाकार हूँ! लोगों को रात में गाना सुनाता हूँ!", "proud", [A("मच्छर", "proud", "chest", "float", head="mosquito", aura="gold")]),
        S("bedroom", "night", "मच्छर", "और जनता इतनी ख़ुश होती है, कि उठ-उठकर तालियाँ बजाती है!", "happy", [A("गुप्ता जी", "angry", "cheeks", "jump"), A("मच्छर", "happy", "wave", "dance", head="mosquito", size=.7)], then=T("clap", ex={"गुप्ता जी": "scream"})),
        ch("bedroom", "night", "पर वो धुएँ वाली कॉइल से डर नहीं लगता?", A("मच्छर", "bored", "hips", head="mosquito", size=.7), ex="think"),
        S("stage", "night", "मच्छर", "अरे वो तो स्टेज वाला धुआँ है! बिना उसके माहौल नहीं बनता!", "excited", [A("मच्छर", "proud", "stretch", "dance", head="mosquito", clones=5)], then=T("rimshot")),
        st("हद है! अगर ये मच्छर मेरे स्टूडियो में आया, तो मैं इसे...", "angry", "point", emo="angry", then=T("buzz", "भिन भिन!", ex={KH: "shock"})),
        S("studio", "night", CH, "सर, हिलना मत! आपके गाल पर बैठा है!", "scared", [A(KH, "scared", "stand", onhead="mosquito"), A(CH, "scream", "point")], then=T("splat", "चटाक!", ex={KH: "scream", CH: "sweet"}, do={KH: "fall"})),
        S("studio", "night", "मच्छर", "धन्यवाद! धन्यवाद! कल रात फिर आऊँगा!", "happy", [A(KH, "scared", "cheeks"), A("मच्छर", "happy", "wave", "float", head="mosquito", size=.7)], then=T("fanfare", ex={KH: "scream"})),
    ], {"मच्छर": "kid_m", "गुप्ता जी": "old_m"}),
    N("भूत ने ख़ुद घर छोड़ दिया! आंटी से डरकर 👻😂", "The Ghost Who Ran Away", "भूत ने ख़ाली किया मकान!", "पुरानी हवेली", {"भूत": "man:ghost", "आंटी": "woman", "अंकल": "oldman"}, "आपके घर भूत टिकेगा?", [
        st("चौंकाने वाली ख़बर! सौ साल पुराना भूत, रातों-रात घर छोड़कर भागा!", "shock", "shock"),
        ch("village", "night", "भूत जी, आप सामान लेकर सड़क पर क्यों बैठे हैं?", A("भूत", "scared", "tray", prop="luggage", alpha=.8), ex="think"),
        S("village", "night", "भूत", "मैं पहली रात डराने गया! ज़ोर से चिल्लाया, हाहाहा!", "scared", [A("भूत", "scream", "stretch", "float", alpha=.8, aura="blue")]),
        S("kitchen", "night", "आंटी", "आ गया? इतनी देर से? चल, पहले बर्तन धो!", "angry", [A("आंटी", "angry", "point"), A("भूत", "shock", "shock", alpha=.8)], then=T("vineboom", ex={"भूत": "scared"})),
        S("kitchen", "night", "भूत", "मैंने कहा मैं भूत हूँ! बोली, तो दीवार के पार वाला जाला भी साफ़ कर देना!", "sad", [A("आंटी", "proud", "hips"), A("भूत", "scared", "tray", prop="broom", alpha=.8)], then=T("rimshot")),
        ch("village", "night", "तो आप अंकल को डरा देते!", A("भूत", "bored", "shrug", alpha=.8)),
        S("living", "night", "अंकल", "डरूँ? बेटा, मेरी शादी को चालीस साल हो गए हैं!", "sarcastic", [A("अंकल", "bored", "shrug"), A("भूत", "shock", "stand", alpha=.8)], then=T("trombone", ex={"भूत": "scared"})),
        S("living", "night", "भूत", "अंकल रोने लगे, तो मैं भी रोने लगा! हम दोनों ने मिलकर बर्तन धोए!", "sad", [A("अंकल", "scared", "chest"), A("भूत", "scared", "chest", alpha=.8)], fall="droplet"),
        st("दुखद! तो अब भूत जी कहाँ रहेंगे?", "scared", "chest"),
        S("village", "night", "आंटी", "भूत! ओ भूत! छत की टंकी कौन भरेगा?", "angry", [A("भूत", "shock", "stand", alpha=.8), A("आंटी", "angry", "point", "enter")], then=T("vineboom", "भागो!", ex={"भूत": "scream"}, do={"भूत": "run"})),
        st("सावधान! आपके घर में अजीब आवाज़ आए, तो डरिए मत, झाड़ू पकड़ा दीजिए!", "smirk", "pointup", emo="funny", then=T("rimshot")),
    ]),
    N("वाई-फ़ाई का पासवर्ड बदला, मोहल्ले में मचा कोहराम 📶😂", "Neighbour Changed the WiFi Password", "वाई-फ़ाई पासवर्ड बदला गया!", "गली नं. 4", {"पप्पू": "boy", "पापा": "man", "दादाजी": "oldman", "वर्मा जी": "man"}, "आप किसका वाई-फ़ाई चलाते हो?", [
        st("आपातकाल! वर्मा जी ने वाई-फ़ाई का पासवर्ड बदल दिया! पूरी गली अंधेरे में!", "shock", "shock"),
        ch("street", "evening", "यहाँ लोग फ़ोन आसमान की तरफ़ उठाकर सिग्नल माँग रहे हैं!", A("पप्पू", "scared", "stretch", prop="mobile phone", clones=4)),
        S("living", "evening", "पप्पू", "बिना इंटरनेट के मैंने पहली बार घर देखा! हमारे यहाँ एक दादाजी भी रहते हैं!", "shock", [A("पप्पू", "shock", "point"), A("दादाजी", "sweet", "wave")], then=T("rimshot")),
        S("living", "evening", "दादाजी", "मैं आठ साल से यहीं बैठा हूँ बेटा!", "sad", [A("दादाजी", "bored", "shrug")], then=T("trombone")),
        S("living", "night", "पापा", "और मुझे पता चला, मेरे बेटे की मूँछ आ गई है! ये कब हुआ?", "shock", [A("पापा", "scream", "cheeks"), A("पप्पू", "normal", "stand")]),
        st("हालात बेक़ाबू! सुना है बच्चे किताबें खोल रहे हैं!", "scared", "cheeks", think="books"),
        ch("street", "night", "वर्मा जी, रहम कीजिए! पासवर्ड बता दीजिए!", A("वर्मा जी", "proud", "hips")),
        S("street", "night", "वर्मा जी", "पासवर्ड बहुत आसान है! सब जानते हैं, बस कोई मानता नहीं!", "sneaky", [A("वर्मा जी", "smirk", "pointup", think="locked")]),
        S("street", "night", "पप्पू", "मेरा जन्मदिन? आपका नाम? एक दो तीन चार?", "scared", [A("पप्पू", "scared", "cheeks", "shake"), A("वर्मा जी", "bored", "hips")]),
        S("street", "night", "वर्मा जी", "पासवर्ड है, पहले मेरी सीढ़ी वापस करो!", "angry", [A("पप्पू", "shock", "stand"), A("वर्मा जी", "angry", "point")], then=T("vineboom", "सीढ़ी!", ex={"पप्पू": "scream"})),
        st("अरे! वो सीढ़ी तो... मेरे ही घर पर है! कैमरा बंद करो!", "scream", "cheeks", "shake", emo="scared", think="ladder", then=T("trombone", do={KH: "exit"})),
    ], {"वर्मा जी": "old_m"}),
    N("आंटी का मोलभाव: दुकानदार ही रो पड़ा 🍅😂", "Bargaining Champion Aunty", "मोलभाव का विश्व रिकॉर्ड!", "सब्ज़ी मंडी", {"आंटी": "woman", "दुकानदार": "man:villager", "पुलिस": "man:police"}, "आपकी मम्मी कितना कम कराती हैं?", [
        st("मंडी से बड़ी ख़बर! एक आंटी ने इतना मोलभाव किया, कि दुकानदार ही बिक गया!", "shock", "shock"),
        ch("street", "day", "भैया, रोइए मत! शुरू से बताइए, क्या हुआ?", A("दुकानदार", "scared", "cheeks")),
        S("street", "day", "आंटी", "टमाटर साठ रुपये? मैं तो दस दूँगी, और धनिया फ़्री!", "angry", [A("आंटी", "angry", "point", prop="tomato"), A("दुकानदार", "shock", "stand", meter=M("रुपये", 60, 10))], then=T("ding", ex={"दुकानदार": "scared"})),
        S("street", "day", "दुकानदार", "मैंने कहा ले जाओ! बोली, इतनी जल्दी मान गए? मतलब पाँच में भी आएगा!", "sad", [A("दुकानदार", "scream", "shrug", "shake")], then=T("rimshot")),
        S("street", "day", "दुकानदार", "आख़िर में मैंने सब्ज़ी भी दी, थैला भी दिया, और रिक्शे का किराया भी!", "sad", [A("दुकानदार", "scared", "tray", prop="money bag"), A("आंटी", "proud", "hips")], then=T("trombone")),
        st("रुकिए! ख़बर मिली है, आंटी अब ट्रैफ़िक पुलिस तक पहुँच गई हैं!", "scared", "phone"),
        S("street", "evening", "पुलिस", "मैडम, सिग्नल तोड़ा है! पाँच सौ का चालान!", "angry", [A("आंटी", "bored", "hips"), A("पुलिस", "angry", "point")]),
        S("street", "evening", "आंटी", "पाँच सौ में तो तीन सिग्नल आते हैं! एक का सही लगाओ!", "sarcastic", [A("आंटी", "angry", "shrug"), A("पुलिस", "shock", "stand")], then=T("vineboom", ex={"पुलिस": "scared"})),
        S("street", "evening", "पुलिस", "मैंने पचास का चालान काटा, और उन्हें घर भी छोड़कर आया!", "sad", [A("पुलिस", "scared", "chest")], then=T("rimshot")),
        S("studio", "night", "आंटी", "ये पाँच मिनट का बुलेटिन? दो मिनट का करो, और मौसम फ़्री में दो!", "angry", [A(KH, "shock", "shock"), A("आंटी", "angry", "point", "enter")], then=T("vineboom", ex={KH: "scream"})),
        st("जी आंटी! कल बारिश होगी, और छाता भी मैं ही दे जाऊँगा!", "scared", "tray", emo="scared", then=T("trombone")),
    ], {"दुकानदार": "old_m"}),
    N("रिश्तेदार से उल्टा सवाल पूछा, आंटी बेहोश 😱😂", "Boy Asks Aunty a Question Back", "लड़के ने पूछा उल्टा सवाल!", "शादी का हॉल", {"राजू": "man", "आंटी": "woman", "डॉक्टर": "man:doctor", "फूफा": "oldman"}, "आपसे कौन सा सवाल पूछते हैं?", [
        st("इतिहास में पहली बार! एक लड़के ने आंटी से उल्टा सवाल पूछ लिया!", "shock", "shock"),
        S("wedding", "evening", "आंटी", "बेटा राजू, नौकरी लगी? शादी कब करोगे? वज़न क्यों बढ़ गया?", "sneaky", [A("आंटी", "smirk", "hips"), A("राजू", "scared", "cheeks")]),
        S("wedding", "evening", "राजू", "आंटी, आपकी बहू आपसे बात क्यों नहीं करती?", "sneaky", [A("आंटी", "smirk", "hips"), A("राजू", "smirk", "chin")], then=T("vineboom", "क्या?!", ex={"आंटी": "scream", "राजू": "proud"}, do={"आंटी": "fall"})),
        ch("wedding", "evening", "सन्नाटा है! बैंड रुक गया, और पनीर भी ठंडा हो गया!", A("फूफा", "shock", "shock")),
        S("hospital", "night", "डॉक्टर", "आंटी को सवाल पूछने की आदत थी, जवाब देने की नहीं! झटका लग गया!", "sad", [A("डॉक्टर", "think", "chin"), A("आंटी", "sleepy", "stand")]),
        st("ख़बर फैलते ही पूरे देश के लड़के सवाल पूछने लगे!", "scared", "cheeks"),
        S("living", "night", "राजू", "फूफा जी, आप हर शादी में नाराज़ क्यों होते हो?", "sneaky", [A("राजू", "proud", "pointup"), A("फूफा", "shock", "stand")]),
        S("living", "night", "फूफा", "क्योंकि... कोई मनाने आता है, तो अच्छा लगता है!", "sad", [A("राजू", "shock", "stand"), A("फूफा", "sweet", "chest")], then=T("sparkle", ex={"राजू": "sweet"}), fall="red heart"),
        ch("hospital", "day", "आंटी जी को होश आ गया! आंटी, देश से कुछ कहेंगी?", A("आंटी", "normal", "hips", "appear")),
        S("hospital", "day", "आंटी", "हाँ! ये टीवी वाला खबरीलाल, इसकी शादी अब तक क्यों नहीं हुई?", "angry", [A("आंटी", "smirk", "point")], then=T("vineboom")),
        st("ये... ये तकनीकी ख़राबी है! सिग्नल चला गया! मम्मी!", "scream", "shock", "shake", emo="scared", then=T("splat", do={KH: "fall"})),
    ]),
    N("मम्मी का 'एक मिनट' बना विश्व रिकॉर्ड ☎️😂", "Mom's One Minute Phone Call", "मम्मी का एक मिनट जारी!", "गुप्ता निवास", {"मम्मी": "woman", "पापा": "man", "पिंकी": "girl", "वैज्ञानिक": "oldman:doctor"}, "आपकी मम्मी का रिकॉर्ड कितना?", [
        st("ताज़ा ख़बर! एक मम्मी ने फ़ोन पर कहा, बस एक मिनट! ये बात सोमवार की है!", "shock", "shock"),
        ch("living", "evening", "आज गुरुवार है! अंकल, आप कब से इंतज़ार कर रहे हैं?", A("पापा", "sleepy", "stand"), ex="think"),
        S("living", "evening", "पापा", "जब फ़ोन शुरू हुआ था, तब मेरे सिर पर बाल थे!", "sad", [A("पापा", "scared", "cheeks")], then=T("rimshot")),
        S("kitchen", "evening", "मम्मी", "अच्छा दीदी, रखती हूँ! ... अरे हाँ, एक बात और सुनो!", "excited", [A("मम्मी", "happy", "phone", prop="telephone receiver"), A("पिंकी", "scream", "shock")], then=T("vineboom", "एक और!", ex={"पिंकी": "scared"})),
        S("kitchen", "evening", "पिंकी", "ये आठवीं बार रखती हूँ बोला है! मैं पाँचवीं क्लास में थी, अब छठी में हूँ!", "sad", [A("पिंकी", "scared", "shrug", meter=M("रखती हूँ", 7, 8))], then=T("ding")),
        S("classroom", "day", "वैज्ञानिक", "हमने नापा! मम्मी का एक मिनट, हमारे चार दिन के बराबर होता है!", "proud", [A("वैज्ञानिक", "proud", "pointup", think="stopwatch")]),
        st("फ़ोन कंपनी ने हाथ जोड़ लिए! तार गरम होकर उसी पर रोटी सिक रही है!", "scared", "cheeks"),
        ch("kitchen", "night", "चमत्कार! मम्मी ने फ़ोन रख दिया! पूरा देश नाच रहा है!", A("पापा", "happy", "stretch", "jump"), fall="party popper"),
        S("kitchen", "night", "पापा", "किससे इतनी बातें कर रही थी? इतनी ज़रूरी बात क्या थी?", "excited", [A("पापा", "think", "chin"), A("मम्मी", "sweet", "stand")]),
        S("kitchen", "night", "मम्मी", "पता नहीं कौन थी! ग़लत नंबर था, पर बहुत अच्छी थी!", "happy", [A("पापा", "shock", "stand"), A("मम्मी", "happy", "wave")], then=T("vineboom", ex={"पापा": "scream"}, do={"पापा": "fall"})),
        st("एक मिनट! मेरी मम्मी का फ़ोन आ रहा है! अगला बुलेटिन, अगले साल!", "scared", "phone", emo="scared", then=T("ring", ex={KH: "scream"})),
    ], hair={"पापा": "bald"}),
    N("डाइट सिर्फ़ सात मिनट चली! फ़्रिज ने खोले राज़ 🍰😂", "The Seven Minute Diet", "बुआ की डाइट का पर्दाफ़ाश!", "बुआ जी का घर", {"बुआ": "woman", "फ़्रिज": "man:robot", "मशीन": "boy:robot"}, "आपकी डाइट कितनी चली?", [
        st("सनसनीख़ेज़! बुआ जी की डाइट सात मिनट में ही दम तोड़ गई!", "shock", "shock", meter=M("मिनट", 0, 7), then=T("ding")),
        ch("kitchen", "day", "बुआ जी, आपने सुबह क़सम खाई थी! फिर क्या हुआ?", A("बुआ", "sweet", "shrug"), ex="think"),
        S("kitchen", "day", "बुआ", "क़सम ही तो खाई थी! ख़ाली पेट क़सम भी नहीं पचती!", "sarcastic", [A("बुआ", "proud", "chest")], then=T("rimshot")),
        ch("kitchen", "night", "अब हमारे साथ है चश्मदीद गवाह, ख़ुद फ़्रिज!", A("फ़्रिज", "normal", "hips"), ex="happy"),
        S("kitchen", "night", "फ़्रिज", "रात दो बजे मेरा दरवाज़ा खुला! बोली, बस देखने आई हूँ!", "sneaky", [A("बुआ", "smirk", "tray", "sneak", prop="shortcake"), A("फ़्रिज", "shock", "shock")]),
        S("kitchen", "night", "फ़्रिज", "देखने आई थी, तो केक की प्लेट किसने चाटी? मैंने?", "angry", [A("फ़्रिज", "angry", "shrug", "shake"), A("बुआ", "sweet", "cheeks")], then=T("vineboom", ex={"बुआ": "scared"})),
        st("और अब वज़न वाली मशीन ने भी इस्तीफ़ा दे दिया है!", "scared", "cheeks"),
        S("gym", "day", "मशीन", "बुआ चप्पल उतारती हैं, चूड़ी उतारती हैं, फिर कहती हैं मैं ख़राब हूँ!", "sad", [A("मशीन", "scared", "cheeks", "shake")], then=T("trombone")),
        S("gym", "day", "बुआ", "बस बहुत हुआ! कल से पक्का, सिर्फ़ सलाद!", "proud", [A("बुआ", "proud", "pointup", think="green salad"), A("मशीन", "bored", "hips")], then=T("rimshot", ex={"मशीन": "smirk"})),
        st("शर्म आनी चाहिए! मुझे देखिए, मैंने एक महीने से मीठा छुआ तक नहीं!", "proud", "chest"),
        S("studio", "night", CH, "सर, आपकी मूँछ पर लड्डू लगा है... और जेब में भी!", "sneaky", [A(KH, "shock", "cheeks"), A(CH, "smirk", "point")], fall="doughnut", then=T("vineboom", "पकड़े गए!", ex={KH: "scream"})),
    ]),
    N("इस बच्चे के जवाब पढ़कर टीचर बेहोश 📝😂", "Funniest Exam Answers", "उत्तर पढ़कर टीचर बेहोश!", "सरकारी स्कूल", {"चिंटू": "boy", "मैडम": "woman:teacher", "पापा": "man"}, "आपका सबसे मज़ेदार जवाब?", [
        st("स्कूल से बड़ी ख़बर! एक बच्चे के जवाब पढ़कर, टीचर तीन बार बेहोश हुईं!", "shock", "shock", meter=M("बेहोश", 0, 3), then=T("thud")),
        ch("classroom", "day", "मैडम, हिम्मत रखिए! पहला जवाब क्या था?", A("मैडम", "scared", "cheeks")),
        S("classroom", "day", "मैडम", "मैंने पूछा, रेल की पटरी लोहे की क्यों होती है? लिखा, ताकि कोई खा न जाए!", "sad", [A("मैडम", "scared", "tray", prop="page facing up")], then=T("rimshot")),
        S("classroom", "day", "चिंटू", "तो ग़लत क्या है? आपने कभी किसी को पटरी खाते देखा?", "sarcastic", [A("मैडम", "shock", "stand"), A("चिंटू", "proud", "shrug")], then=T("vineboom", ex={"मैडम": "scared"})),
        S("classroom", "day", "मैडम", "फिर पूछा, आधी रात को सूरज कहाँ जाता है? लिखा, मम्मी से पूछकर बताऊँगा!", "sad", [A("मैडम", "scream", "shrug", "shake"), A("चिंटू", "sweet", "wave")], then=T("trombone")),
        S("classroom", "day", "चिंटू", "और आख़िरी सवाल था, अपने टीचर पर निबंध लिखो!", "sneaky", [A("चिंटू", "smirk", "pointup")]),
        S("classroom", "day", "मैडम", "इसने लिखा, नमूना देखने के लिए, कृपया सामने देखें!", "angry", [A("मैडम", "scream", "shock"), A("चिंटू", "happy", "hips")], then=T("splat", ex={"चिंटू": "shock"}, do={"मैडम": "fall"})),
        st("देश पूछ रहा है! इस बच्चे के पिताजी कहाँ हैं?", "angry", "point"),
        ch("classroom", "evening", "अंकल, आप ये जवाब पढ़कर शर्मिंदा हैं?", A("पापा", "proud", "hips", "enter")),
        S("classroom", "evening", "पापा", "शर्मिंदा? मेरे ही जवाब हैं! बीस साल पहले यही लिखे थे, इसी स्कूल में!", "proud", [A("पापा", "proud", "chest", aura="gold"), A("चिंटू", "happy", "stretch", "jump")], then=T("fanfare")),
        S("classroom", "evening", "पापा", "और मैडम, मेरा रिज़ल्ट अभी तक नहीं आया! मैं अब भी इसी क्लास में हूँ!", "sad", [A("मैडम", "shock", "shock"), A("पापा", "sweet", "tray", prop="backpack")], then=T("vineboom", ex={"मैडम": "scream"}, do={"मैडम": "fall"})),
        st("चौथी बार बेहोश! ये था बकवास बुलेटिन, पढ़ाई करते रहिए!", "smirk", "pointup", emo="funny", then=T("rimshot")),
    ], {"पापा": "old_m"}),
]
