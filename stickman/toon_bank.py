"""Haath ki likhi kahaniyan (AI ki kahani kamzor ho to inme se, jo abhi tak na chali ho). Naya jodna: K_(...) ek aur."""


def S(place, time, by, say, emo, who, **kw):
    return dict(place=place, time=time, by=by or "narrator", say=say, emo=emo, who=who, **kw)


def A(id, ex="normal", pose="stand", do="none", **kw):
    return dict(id=id, ex=ex, pose=pose, do=do, **{k: v for k, v in kw.items() if k == "prop"}, fx={k: v for k, v in kw.items() if k != "prop"})


def T(sfx=None, text=None, **kw):
    """bolne ke baad: T("ding", "+1", ex={..}, do={..})"""
    return {k: v for k, v in dict(kw, sfx=sfx, text=text).items() if v}


def K_(title, en, hook, cast, end, shots, tags=()):
    c = {n: dict(type=(v.split(":") + [""])[0], role=(v.split(":") + [""])[1]) for n, v in cast.items()}
    return dict(title=title, en=en, hook=list(hook), cast=c, end=end, shots=shots, tags=["hindi comedy", "cartoon", "funny story", *tags])


M = lambda label, n, to=None: dict(label=label, n=n, to=n if to is None else to)

MORE = [
    K_("फ़ोन बोला: बस करो भाई! 📱", "When My Phone Started Talking", ("जब मेरा फ़ोन", "बोलने लगा!"), {"राहुल": "man", "फ़ोन": "man:robot"}, "आपका फ़ोन क्या बोलेगा?", [
        S("bedroom", "night", None, "रात के तीन बजे, मेरा फ़ोन अचानक बोल पड़ा!", "shock", [A("राहुल", "shock", "phone"), A("फ़ोन", "angry", "hips", "appear", head="mobile phone")]),
        S("bedroom", "night", "फ़ोन", "भाई, अब सो जा! मेरी भी आँखें दुखती हैं!", "angry", [A("राहुल", "scared", "cheeks"), A("फ़ोन", "angry", "point", head="mobile phone")]),
        S("bedroom", "night", "राहुल", "बस एक आख़िरी वीडियो!", "funny", [A("राहुल", "sweet", "pointup"), A("फ़ोन", "bored", "hips", head="mobile phone")]),
        S("bedroom", "night", "फ़ोन", "ये तूने आज दो सौ बार बोला है!", "sarcastic", [A("राहुल", "shock", "stand", meter=M("आख़िरी", 199, 200)), A("फ़ोन", "angry", "shrug", head="mobile phone")], then=T("ding", ex={"राहुल": "scared"})),
        S("office", "day", "फ़ोन", "बॉस सुनो! कल ये बीमार नहीं था, पिक्चर देख रहा था!", "excited", [A("राहुल", "scream", "shock", "shake"), A("फ़ोन", "happy", "pointup", "jump", head="mobile phone")]),
        S("living", "evening", "फ़ोन", "मम्मी, ये खाना अच्छा बोलकर बाहर से मँगाता है!", "sneaky", [A("राहुल", "scream", "cheeks"), A("फ़ोन", "smirk", "point", head="mobile phone")]),
        S("street", "evening", "राहुल", "बस! मैं तुझे बेच दूँगा!", "angry", [A("राहुल", "angry", "point"), A("फ़ोन", "proud", "hips", head="mobile phone")]),
        S("street", "evening", "फ़ोन", "बेच दे! फिर तेरी सारी फ़ोटो नया मालिक देखेगा!", "proud", [A("राहुल", "shock", "stand"), A("फ़ोन", "smirk", "chest", head="mobile phone")],
          then=T("vineboom", ex={"राहुल": "scream"}, pose={"राहुल": "shock"})),
        S("bedroom", "night", "राहुल", "सो जाओ राजा... कल नया कवर दिलाऊँगा!", "sweet", [A("राहुल", "sweet", "wave"), A("फ़ोन", "happy", "stand", "dance", head="mobile phone", aura="gold")])]),
    K_("राजा जी मेट्रो में फँस गए 👑", "A King Rides the Metro", ("जब राजा जी", "मेट्रो में चढ़े!"), {"राजा": "man:king", "लड़की": "woman", "गार्ड": "man:police"}, "राजा को कहाँ भेजें?", [
        S("metro", "day", None, "पाँच सौ साल पुराने राजा, सीधे मेट्रो में आ टपके!", "shock", [A("राजा", "shock", "shock", "appear"), A("लड़की", "bored", "phone", prop="mobile phone")]),
        S("metro", "day", "राजा", "वाह! इतना लंबा रथ! घोड़े कहाँ बँधे हैं?", "proud", [A("राजा", "proud", "pointup"), A("लड़की", "think", "stand")]),
        S("metro", "day", "लड़की", "अंकल, शूटिंग वाले कपड़े में घर जा रहे हो?", "sarcastic", [A("राजा", "angry", "hips"), A("लड़की", "smirk", "point")]),
        S("metro", "day", "राजा", "मूर्ख! सिंहासन ख़ाली करो, हम बैठेंगे!", "angry", [A("राजा", "angry", "point", "shake"), A("लड़की", "bored", "hips")]),
        S("metro", "day", "लड़की", "यहाँ सीट के लिए युद्ध होता है महाराज!", "funny", [A("राजा", "shock", "cheeks", think="crossed swords"), A("लड़की", "proud", "chest")]),
        S("metro", "day", "गार्ड", "मुकुट वाले भाई साहब, टिकट दिखाओ!", "angry", [A("राजा", "scared", "stand"), A("गार्ड", "angry", "point", "enter")]),
        S("metro", "day", "राजा", "टिकट? ये पूरा राज्य हमारा है!", "proud", [A("राजा", "proud", "stretch"), A("गार्ड", "bored", "hips")], then=T("scratch", ex={"गार्ड": "angry"})),
        S("police", "evening", "राजा", "मंत्री जी को बुलाओ! जुर्माना कितना है?", "sad", [A("राजा", "scared", "cheeks"), A("गार्ड", "smirk", "hips", meter=M("रुपये", 0, 200))]),
        S("metro", "evening", "राजा", "रुको! पहले उतरने दो, फिर चढ़ो! ये राजा का हुक्म है!", "excited", [A("राजा", "happy", "pointup", "jump", prop="megaphone"), A("लड़की", "happy", "wave")], card="अगले दिन: नई नौकरी", then=T("fanfare", ex={"लड़की": "sweet"}))]),
    K_("जिन्न ने इच्छा गलत समझ ली 🧞", "The Literal Genie", ("जिन्न ने तीन", "इच्छाएँ बिगाड़ीं!"), {"मोनू": "man", "जिन्न": "man:ghost"}, "आप क्या माँगते?", [
        S("beach", "day", None, "मोनू को समुद्र किनारे एक जिन्न मिला, जो थोड़ा बहरा था!", "excited", [A("मोनू", "shock", "shock"), A("जिन्न", "happy", "wave", "float", aura="purple")]),
        S("beach", "day", "मोनू", "मुझे बहुत बड़ा आदमी बना दो!", "excited", [A("मोनू", "happy", "stretch"), A("जिन्न", "think", "chin", aura="purple")]),
        S("beach", "day", "जिन्न", "लो जी, बड़ा आदमी तैयार!", "proud", [A("मोनू", "shock", "shock", "grow"), A("जिन्न", "proud", "pointup", aura="purple")]),
        S("beach", "day", "मोनू", "अरे ऐसे नहीं! मुझे छोटा करो, जल्दी!", "scared", [A("मोनू", "scream", "shock", size=1.35), A("जिन्न", "normal", "chin", aura="purple")]),
        S("beach", "day", "जिन्न", "छोटा? ये तो और आसान है!", "happy", [A("मोनू", "scream", "shock", "shrink"), A("जिन्न", "happy", "pointup", aura="purple")]),
        S("beach", "day", "मोनू", "पैसा चाहिए मुझे! बस पैसा ही पैसा!", "angry", [A("मोनू", "angry", "point", "jump", size=.45), A("जिन्न", "think", "hips", aura="purple")]),
        S("beach", "evening", "जिन्न", "भैंसा ही भैंसा? जो हुक्म!", "excited", [A("मोनू", "shock", "shock", size=.45), A("जिन्न", "proud", "pointup", "float", aura="purple")], fall="water buffalo", then=T("vineboom", "भैंसा!", ex={"मोनू": "scream"})),
        S("village", "day", "मोनू", "दूध ले लो दूध! सौ भैंसों का ताज़ा दूध!", "happy", [A("मोनू", "happy", "wave", prop="glass of milk"), A("जिन्न", "bored", "tray", prop="water buffalo")], card="एक साल बाद"),
        S("village", "day", "जिन्न", "देखा? आख़िर बड़ा आदमी बना ही दिया!", "proud", [A("मोनू", "proud", "hips", aura="gold"), A("जिन्न", "happy", "chest")], fall="money bag", then=T("fanfare", ex={"मोनू": "happy"}))]),
    K_("समोसा किसने चुराया? 🕵️", "Who Stole the Samosa?", ("आख़िरी समोसा", "किसने खाया?"), {"जासूस": "boy", "दादी": "oldwoman", "पापा": "man", "मम्मी": "woman"}, "आपके घर का चोर कौन?", [
        S("kitchen", "evening", None, "रसोई से आख़िरी समोसा गायब था, और घर में चार लोग थे!", "scared", [A("दादी", "normal"), A("जासूस", "shock", "pointup"), A("पापा", "sweet")]),
        S("living", "evening", "जासूस", "कोई नहीं हिलेगा! सब पर शक है!", "angry", [A("जासूस", "angry", "point", "walk", prop="magnifying glass")]),
        S("living", "evening", "पापा", "मैं तो डाइट पर हूँ बेटा!", "scared", [A("जासूस", "think", "chin"), A("पापा", "scared", "shrug", think="dumpling")]),
        S("living", "evening", "जासूस", "तो मूँछ पर चटनी कहाँ से आई?", "sneaky", [A("जासूस", "smirk", "point"), A("पापा", "scream", "cheeks")], then=T("vineboom", ex={"जासूस": "proud"})),
        S("living", "evening", "पापा", "वो... वो सुबह वाले समोसे की है!", "scared", [A("जासूस", "shock", "stand"), A("पापा", "scared", "cheeks", "shake")]),
        S("bedroom", "night", "दादी", "मेरे तो दाँत ही नहीं हैं, मैं कैसे खाऊँगी!", "sad", [A("जासूस", "think", "chin"), A("दादी", "sweet", "shrug")]),
        S("kitchen", "night", "मम्मी", "जासूस जी, ज़रा अपनी जेब दिखाओ!", "angry", [A("जासूस", "shock", "stand"), A("मम्मी", "angry", "hips")]),
        S("kitchen", "night", "जासूस", "ये... ये तो सबूत है! अदालत में दिखाना था!", "scared", [A("जासूस", "scared", "tray", prop="dumpling"), A("मम्मी", "angry", "point")],
          then=T("trombone", "पकड़ा गया!", ex={"जासूस": "scream", "मम्मी": "smirk"}))]),
    K_("साल 2126 की क्लास 🤖", "School in the Year 2126", ("साल इक्कीस सौ", "छब्बीस का स्कूल!"), {"टीचर": "man:robot", "चिंटू": "boy", "पिंकी": "girl"}, "आप उस स्कूल जाते?", [
        S("classroom", "day", None, "सौ साल बाद, इतिहास की क्लास में हमारे बारे में पढ़ाया जा रहा है!", "excited", [A("टीचर", "normal", "pointup"), A("चिंटू", "bored")]),
        S("classroom", "day", "टीचर", "बच्चों, पुराने लोग रील देखते थे, दिन में छह घंटे!", "news", [A("टीचर", "proud", "point"), A("चिंटू", "shock", "shock")]),
        S("classroom", "day", "पिंकी", "छह घंटे? तो वो काम कब करते थे?", "shock", [A("चिंटू", "think", "chin"), A("पिंकी", "shock", "cheeks")]),
        S("classroom", "day", "टीचर", "वैज्ञानिक आज तक ये पता नहीं लगा पाए!", "sad", [A("टीचर", "bored", "shrug", think="red question mark")]),
        S("classroom", "day", "चिंटू", "और सर, ये ओटीपी कौन थे? कोई राजा?", "funny", [A("टीचर", "think", "chin"), A("चिंटू", "think", "pointup")]),
        S("classroom", "day", "टीचर", "पता नहीं, पर सब उनका दो मिनट इंतज़ार करते थे!", "proud", [A("टीचर", "proud", "chest"), A("पिंकी", "happy", "wave")], then=T("rimshot", ex={"पिंकी": "shock"})),
        S("classroom", "day", "पिंकी", "सर, क्या उस समय भी होमवर्क होता था?", "sneaky", [A("टीचर", "normal"), A("पिंकी", "sweet", "pointup")]),
        S("classroom", "day", "टीचर", "हाँ! इंसान बदल गए, पर होमवर्क आज भी मिलेगा!", "happy", [A("टीचर", "happy", "stretch", "dance"), A("चिंटू", "scream", "shock"), A("पिंकी", "scream", "cheeks")], fall="books",
          then=T("trombone", ex={"टीचर": "proud"}))]),
    K_("कुत्ते ने इंटरव्यू दिया 🐶", "Interview With My Dog", ("मेरे कुत्ते ने", "सब सच बता दिया!"), {"रिपोर्टर": "woman", "शेरू": "man", "मालिक": "man"}, "आपका पालतू क्या बोलता?", [
        S("park", "day", "रिपोर्टर", "आज हमारे साथ हैं शेरू, जो पहली बार बोल रहे हैं!", "excited", [A("रिपोर्टर", "happy", "tray", prop="microphone"), A("शेरू", "happy", "wave", head="dog face")]),
        S("park", "day", "शेरू", "नमस्ते! सबसे पहले, गेंद फेंकना बंद करो!", "angry", [A("रिपोर्टर", "shock"), A("शेरू", "angry", "point", head="dog face", think="tennis")]),
        S("park", "day", "शेरू", "मैं लाता हूँ, तुम फिर फेंक देते हो! चाहिए या नहीं?", "angry", [A("शेरू", "angry", "shrug", "shake", head="dog face")]),
        S("park", "day", "रिपोर्टर", "और आप रात को भौंकते क्यों हैं?", "normal", [A("रिपोर्टर", "think", "tray", prop="microphone"), A("शेरू", "normal", "hips", head="dog face")]),
        S("street", "night", "शेरू", "सामने वाले कुत्ते से गपशप! हमारा भी ग्रुप है!", "funny", [A("शेरू", "happy", "stretch", "dance", head="dog face", clones=3)]),
        S("living", "evening", "मालिक", "शेरू! मेरा जूता तूने चबाया था?", "angry", [A("शेरू", "sweet", "cheeks", head="dog face"), A("मालिक", "angry", "point", prop="running shoe")]),
        S("living", "evening", "शेरू", "ग़लती बदबू की है, मेरी नहीं!", "sarcastic", [A("शेरू", "proud", "shrug", head="dog face"), A("मालिक", "shock", "cheeks")], then=T("rimshot", ex={"मालिक": "bored"})),
        S("living", "night", "मालिक", "तो तू मुझसे प्यार नहीं करता?", "sad", [A("शेरू", "normal", head="dog face"), A("मालिक", "scared", "chest")]),
        S("living", "night", "शेरू", "पागल! मैं हर शाम दरवाज़े पर बस तेरा इंतज़ार करता हूँ।", "sweet", [A("शेरू", "sweet", "wave", head="dog face", aura="gold"), A("मालिक", "sweet", "cheeks")], fall="red heart", then=T("sparkle", ex={"मालिक": "happy"}))]),
    K_("सबसे बेकार सुपरपावर 🦸", "The Most Useless Superpower", ("सबसे बेकार", "सुपरपावर वाला हीरो!"), {"पप्पू": "man", "चोर": "man", "पुलिस": "woman:police"}, "आपको कौन सी पावर चाहिए?", [
        S("rooftop", "night", None, "बिजली गिरी, और पप्पू को मिल गई एक सुपरपावर!", "shock", [A("पप्पू", "shock", "stretch", "float", aura="blue")], weather="storm"),
        S("rooftop", "night", "पप्पू", "मैं... मैं चाय को दूर से ठंडा कर सकता हूँ!", "excited", [A("पप्पू", "happy", "point", prop="hot beverage", aura="blue")], then=T("trombone", ex={"पप्पू": "bored"})),
        S("police", "day", "पुलिस", "चाय ठंडी? बेटा, ये काम तो मीटिंग भी कर देती है!", "sarcastic", [A("पप्पू", "scared", "stand"), A("पुलिस", "smirk", "hips")]),
        S("street", "evening", "चोर", "सब अपने पैसे निकालो! जल्दी!", "angry", [A("चोर", "angry", "point", "enter"), A("पुलिस", "shock", "shock")]),
        S("street", "evening", "चोर", "पहले मैं अपनी गरम चाय पी लूँ!", "lazy", [A("पप्पू", "think", "chin"), A("चोर", "happy", "tray", prop="hot beverage")]),
        S("street", "evening", "पप्पू", "यही मौक़ा है! चाय, ठंडी हो जा!", "excited", [A("पप्पू", "angry", "point", "shake", aura="blue"), A("चोर", "sweet", "tray", prop="hot beverage")], weather="snow"),
        S("street", "evening", "चोर", "ठंडी चाय? इससे अच्छा तो जेल चला जाऊँ!", "sad", [A("पप्पू", "proud", "hips"), A("चोर", "scream", "cheeks")], then=T("splat", do={"चोर": "fall"}, ex={"पप्पू": "happy"})),
        S("stage", "night", "पुलिस", "देश के नए हीरो, चाय मैन के लिए तालियाँ!", "excited", [A("पप्पू", "proud", "hips", aura="gold"), A("पुलिस", "happy", "wave", "jump")], fall="party popper", then=T("fanfare"))]),
    K_("दादी पहुँचीं जिम 💪", "Grandma Joins the Gym", ("दादी पहुँचीं", "जिम में!"), {"दादी": "oldwoman", "ट्रेनर": "man", "रोहन": "man"}, "आपकी दादी कितनी ताक़तवर?", [
        S("gym", "day", None, "अस्सी साल की दादी, पहली बार जिम पहुँचीं!", "excited", [A("दादी", "proud", "hips", "enter"), A("ट्रेनर", "shock", "cheeks")]),
        S("gym", "day", "ट्रेनर", "अम्मा, आप ये छोटा वाला डंबल उठाइए!", "sweet", [A("दादी", "bored", "hips"), A("ट्रेनर", "sweet", "tray", prop="person lifting weights")]),
        S("gym", "day", "दादी", "बेटा, मैंने तीस साल कुएँ से पानी खींचा है!", "proud", [A("दादी", "proud", "pointup", think="bucket"), A("ट्रेनर", "normal")]),
        S("gym", "day", None, "और दादी ने एक हाथ से, ट्रेनर को ही उठा दिया!", "shock", [A("दादी", "happy", "stretch"), A("ट्रेनर", "scream", "shock", "float")], then=T("vineboom", "बाप रे!")),
        S("gym", "day", "रोहन", "दादी, आपका प्रोटीन क्या है?", "shock", [A("दादी", "smirk", "hips"), A("रोहन", "shock", "chin")]),
        S("kitchen", "day", "दादी", "घी! और थोड़ा सा और घी!", "happy", [A("दादी", "happy", "tray", prop="pot of food")], then=T("ding", "+घी")),
        S("gym", "evening", "ट्रेनर", "अम्मा, आज से आप ट्रेनर, मैं आपका स्टूडेंट!", "excited", [A("दादी", "proud", "chest"), A("ट्रेनर", "sweet", "chest", "bow")]),
        S("gym", "evening", "दादी", "चलो सब! सौ उठक-बैठक, और बाद में सबको लड्डू!", "excited", [A("ट्रेनर", "scared", "stretch", "jump"), A("दादी", "angry", "pointup"), A("रोहन", "scream", "stretch", "jump")], then=T("fanfare", ex={"दादी": "happy"}))]),
    K_("मोहल्ले की अफ़वाह 📢", "How a Rumour Grows", ("एक छींक से बनी", "सबसे बड़ी ख़बर!"), {"गोलू": "man", "आंटी": "woman", "चाचा": "oldman", "बच्चा": "boy"}, "आपके मोहल्ले की अफ़वाह?", [
        S("street", "day", "गोलू", "आ... आ... आक्छी!", "funny", [A("गोलू", "shock", "cheeks", "jump"), A("आंटी", "think", "chin")], then=T("splat", ex={"आंटी": "shock"})),
        S("street", "day", "आंटी", "सुनो जी! गोलू को ज़ुकाम हो गया है!", "sneaky", [A("आंटी", "smirk", "phone", prop="mobile phone"), A("चाचा", "shock", "chin")]),
        S("park", "day", "चाचा", "अरे सुना? गोलू की हालत बहुत ख़राब है!", "scared", [A("चाचा", "scared", "chest"), A("बच्चा", "shock", "cheeks")]),
        S("rooftop", "evening", "बच्चा", "गोलू भैया को अंतरिक्ष वाली बीमारी है!", "excited", [A("बच्चा", "scream", "stretch", "jump", think="alien monster"), A("आंटी", "shock", "shock")]),
        S("village", "evening", None, "शाम तक ख़बर गाँव पहुँची, कि गोलू अब एलियन है!", "shock", [A("चाचा", "scream", "shock", "run", think="flying saucer")]),
        S("street", "night", "आंटी", "एलियन को देखने की टिकट, सिर्फ़ दस रुपये!", "happy", [A("आंटी", "happy", "wave", meter=M("कमाई", 10, 9500))], then=T("ding", ex={"आंटी": "proud"})),
        S("bedroom", "night", "गोलू", "मेरे घर के बाहर इतनी भीड़ क्यों है?", "scared", [A("गोलू", "think", "chin")]),
        S("street", "night", "गोलू", "क्या? एलियन? मैं भी देखूँगा! एक टिकट देना!", "excited", [A("गोलू", "happy", "wave", "jump"), A("आंटी", "smirk", "tray", prop="ticket")], then=T("rimshot", ex={"आंटी": "shock"}))]),
    K_("चप्पल की आत्मकथा 🩴", "Autobiography of a Slipper", ("मैं मम्मी की", "चप्पल हूँ!"), {"चप्पल": "woman", "बंटी": "boy", "मम्मी": "woman"}, "आपने कितनी खाई हैं?", [
        S("living", "day", "चप्पल", "मैं मम्मी की चप्पल हूँ, इस घर की सबसे तेज़ मिसाइल!", "proud", [A("चप्पल", "proud", "hips", head="thong sandal", aura="red")]),
        S("living", "day", "चप्पल", "मेरा निशाना बीस साल में एक बार नहीं चूका!", "proud", [A("चप्पल", "proud", "pointup", head="thong sandal", meter=M("निशाने", 999, 1000))], then=T("ding")),
        S("kitchen", "day", "बंटी", "मम्मी, मैंने कोई बिस्किट नहीं खाया!", "scared", [A("बंटी", "scared", "cheeks", prop="cookie"), A("मम्मी", "angry", "hips")]),
        S("kitchen", "day", "चप्पल", "लो, मेरी ड्यूटी का समय हो गया!", "excited", [A("चप्पल", "smirk", "stretch", "spin", head="thong sandal")]),
        S("living", "day", None, "बंटी भागा, पर चप्पल मोड़ पर भी मुड़ जाती है!", "excited", [A("बंटी", "scream", "shock", "run"), A("चप्पल", "angry", "point", "run", head="thong sandal")], then=T("splat", "ठाँय!", do={"बंटी": "fall"})),
        S("bedroom", "night", "चप्पल", "पर एक राज़ बताऊँ? मम्मी हमेशा धीरे फेंकती हैं।", "sneaky", [A("चप्पल", "sweet", "chest", head="thong sandal")]),
        S("bedroom", "night", "मम्मी", "ज़्यादा लगी तो नहीं मेरे बच्चे को?", "sad", [A("बंटी", "sleepy", "stand"), A("मम्मी", "sweet", "chest")], fall="red heart"),
        S("bedroom", "night", "बंटी", "नहीं मम्मी... वैसे बिस्किट सच में मैंने ही खाया था!", "sneaky", [A("बंटी", "smirk", "shrug"), A("मम्मी", "shock", "stand")], then=T("vineboom", "फिर से!", ex={"मम्मी": "angry", "बंटी": "scream"}))]),
    K_("एलियन ने पहली बार पानी-पूरी खाई 👽", "Alien Tries Pani Puri", ("एलियन बनाम", "पानी-पूरी!"), {"एलियन": "man:alien", "भैया": "man", "नेहा": "woman"}, "आप कितनी खा सकते हो?", [
        S("street", "evening", None, "एक एलियन धरती पर कब्ज़ा करने आया, पर पहले उसे भूख लगी!", "scared", [A("एलियन", "angry", "point", "appear", aura="green"), A("नेहा", "shock", "cheeks")]),
        S("street", "evening", "एलियन", "इंसानों! सरेंडर करो! और... ये गोल चीज़ क्या है?", "angry", [A("एलियन", "think", "chin"), A("भैया", "sweet", "wave")]),
        S("street", "evening", "भैया", "पानी-पूरी है साहब! तीखी या मीठी?", "happy", [A("एलियन", "bored", "hips"), A("भैया", "happy", "tray", prop="falafel")]),
        S("street", "evening", "एलियन", "मैंने सूरज पर नहाया है! सबसे तीखी लाओ!", "proud", [A("एलियन", "proud", "chest", think="sun"), A("भैया", "smirk", "hips")]),
        S("street", "evening", "एलियन", "आग! मेरे चारों पेट में आग लग गई!", "scared", [A("एलियन", "scream", "shock", "shake", aura="red", onhead="fire"), A("भैया", "happy", "hips")], then=T("vineboom")),
        S("street", "evening", "नेहा", "अब सूखी पापड़ी माँगो, वो फ़्री होती है!", "sneaky", [A("एलियन", "shock", "stand"), A("नेहा", "smirk", "pointup")]),
        S("space", "night", "एलियन", "कप्तान, हमला रद्द! इनके पास बहुत ख़तरनाक हथियार है!", "scared", [A("एलियन", "scared", "phone", prop="telephone receiver")]),
        S("street", "night", "एलियन", "भैया, एक प्लेट और! थोड़ी कम तीखी!", "sweet", [A("एलियन", "sweet", "wave", clones=5), A("भैया", "shock", "shock")], card="अगले दिन", then=T("fanfare", ex={"भैया": "happy"}))]),
    K_("रोबोट वेटर बनाम फूफा जी 🍛", "Robot Waiter at a Wedding", ("शादी में रोबोट", "परोसने लगा खाना!"), {"रोबोट": "man:robot", "फूफा": "oldman", "दुल्हन": "woman:bride"}, "आप पनीर कितना लेते हो?", [
        S("wedding", "evening", None, "शादी में खाना परोसने के लिए, एक रोबोट बुलाया गया!", "excited", [A("रोबोट", "normal", "tray", "enter", prop="pot of food"), A("फूफा", "think", "chin")]),
        S("wedding", "evening", "रोबोट", "नियम एक: हर मेहमान को, सिर्फ़ दो टुकड़े पनीर!", "news", [A("रोबोट", "normal", "pointup"), A("फूफा", "shock", "shock")]),
        S("wedding", "evening", "फूफा", "दो टुकड़े? मैं लड़के का फूफा हूँ!", "angry", [A("रोबोट", "bored", "tray", prop="pot of food"), A("फूफा", "angry", "point", "shake")]),
        S("wedding", "evening", "रोबोट", "फूफा शब्द मिला। ख़तरे का स्तर, बहुत ऊँचा!", "scared", [A("रोबोट", "scared", "shock", "shake", aura="red", meter=M("ख़तरा", 10, 100)), A("फूफा", "angry", "hips")], then=T("beep")),
        S("wedding", "evening", "फूफा", "अब मैं नाराज़ हूँ! मैं खाना ही नहीं खाऊँगा!", "angry", [A("रोबोट", "scared", "cheeks"), A("फूफा", "angry", "hips")], then=T("scratch", do={"फूफा": "exit"})),
        S("wedding", "night", "दुल्हन", "रोबोट जी, जल्दी मनाओ! वरना शादी रुक जाएगी!", "scared", [A("रोबोट", "think", "chin"), A("दुल्हन", "scared", "cheeks")]),
        S("wedding", "night", "रोबोट", "फूफा जी, पूरा पनीर आपका! सिस्टम हार मानता है!", "sad", [A("रोबोट", "scared", "tray", "bow", prop="pot of food"), A("फूफा", "bored", "hips")]),
        S("wedding", "night", "फूफा", "ठीक है बेटा, पर रायता कहाँ है?", "proud", [A("रोबोट", "shock", "shock"), A("फूफा", "proud", "hips", aura="gold")], then=T("trombone", do={"रोबोट": "fall"}))]),
    K_("नींद बेचने वाला 😴", "The Man Who Sold Sleep", ("एक आदमी जो", "नींद बेचता था!"), {"सेठ": "oldman", "मज़दूर": "man:villager", "नीनू": "girl"}, "आपकी नींद की क़ीमत?", [
        S("street", "night", None, "एक शहर में ऐसी दुकान खुली, जहाँ नींद बिकती थी!", "sneaky", [A("मज़दूर", "sleepy", "chest"), A("सेठ", "scared", "cheeks", think="zzz")]),
        S("street", "night", "सेठ", "मेरे पास सब कुछ है, बस नींद नहीं आती!", "sad", [A("मज़दूर", "normal"), A("सेठ", "scared", "chest", think="money bag")]),
        S("street", "night", "मज़दूर", "मैं थककर आता हूँ, नींद तो मुफ़्त मिल जाती है!", "happy", [A("मज़दूर", "happy", "shrug"), A("सेठ", "shock")]),
        S("street", "night", "सेठ", "अपनी नींद बेच दो! दस लाख दूँगा!", "excited", [A("मज़दूर", "shock", "cheeks"), A("सेठ", "happy", "tray", prop="money bag", meter=M("रुपये", 0, 1000000))], then=T("ding")),
        S("village", "night", None, "उस रात सेठ सो गया, और मज़दूर पैसे गिनता जागता रहा।", "sad", [A("मज़दूर", "scared", "tray", prop="money bag")]),
        S("village", "night", "नीनू", "पापा, आज कहानी नहीं सुनाओगे?", "sad", [A("नीनू", "sweet", "chest"), A("मज़दूर", "shock", "stand")]),
        S("street", "day", "मज़दूर", "सेठ जी, पैसे वापस लो, मुझे मेरी नींद दे दो!", "sad", [A("मज़दूर", "scared", "tray", prop="money bag"), A("सेठ", "sleepy", "stand")]),
        S("village", "night", "नीनू", "और फिर राजा सो गया... पापा? पापा भी सो गए!", "sweet", [A("नीनू", "sweet", "wave"), A("मज़दूर", "sleepy", "stand", "sleep")], fall="star", then=T("sparkle", ex={"नीनू": "happy"}))]),
    K_("उल्टा दिन: बच्चे बने टीचर 🔄", "Opposite Day at School", ("आज बच्चे टीचर,", "टीचर बच्चे!"), {"सर": "man:teacher", "टीना": "girl", "गोलू": "boy"}, "आप टीचर को क्या सज़ा देते?", [
        S("classroom", "day", None, "एक सुबह स्कूल में सब उल्टा हो गया!", "shock", [A("टीना", "proud", "hips", "grow"), A("सर", "scared", "cheeks", "shrink")]),
        S("classroom", "day", "टीना", "सर! कल का होमवर्क दिखाओ!", "angry", [A("टीना", "angry", "point"), A("सर", "scared", "stand", size=.7)]),
        S("classroom", "day", "सर", "मैडम, वो... मेरा कुत्ता खा गया!", "scared", [A("टीना", "bored", "hips"), A("सर", "sweet", "shrug", size=.7, think="dog")]),
        S("classroom", "day", "टीना", "यही बहाना मैंने दिया था, तब आपने माना था?", "sarcastic", [A("टीना", "smirk", "point"), A("सर", "shock", "cheeks", size=.7)], then=T("vineboom", ex={"सर": "scream"})),
        S("classroom", "day", "गोलू", "सर, बाहर मुर्गा बन जाओ!", "excited", [A("सर", "scream", "shock", "shake", size=.7, head="rooster"), A("गोलू", "happy", "pointup", "jump")]),
        S("park", "day", "सर", "बेंच पर बैठना कितना मुश्किल है! कमर टूट गई!", "sad", [A("सर", "scared", "chest", size=.7), A("गोलू", "smirk", "hips")]),
        S("classroom", "evening", "टीना", "और हमारे लिए समझाना कितना मुश्किल है, सब हल्ला करते हैं!", "sad", [A("टीना", "scared", "cheeks"), A("गोलू", "happy", "stretch", "dance")]),
        S("classroom", "evening", "सर", "चलो समझौता! आज होमवर्क नहीं!", "happy", [A("टीना", "happy", "stretch", "jump"), A("सर", "happy", "wave"), A("गोलू", "happy", "stretch", "jump")], fall="party popper", then=T("fanfare", "छुट्टी!"))]),
    K_("डरावनी हवेली का सच 👻", "Secret of the Haunted House", ("हवेली से रात को", "आवाज़ आती थी!"), {"रवि": "man", "सोनू": "man", "भूतनी": "woman:ghost"}, "आप अंदर जाते?", [
        S("village", "night", None, "गाँव की पुरानी हवेली से, हर रात रोने की आवाज़ आती थी!", "scared", [A("रवि", "scared", "cheeks", "sneak"), A("सोनू", "scared", "chest")], weather="storm"),
        S("village", "night", "सोनू", "भाई, तू आगे चल, मैं पीछे से हिम्मत देता हूँ!", "scared", [A("रवि", "bored", "hips"), A("सोनू", "scared", "chest", "shake")]),
        S("living", "night", "रवि", "क... कौन है वहाँ?", "scared", [A("रवि", "scared", "tray", prop="flashlight"), A("सोनू", "scream", "cheeks")]),
        S("living", "night", "भूतनी", "मैं हूँ... सौ साल से इंतज़ार कर रही हूँ!", "sad", [A("भूतनी", "scared", "stretch", "float", alpha=.7, aura="blue")], then=T("vineboom")),
        S("living", "night", "सोनू", "क... किसका इंतज़ार? बदला लेने का?", "scared", [A("सोनू", "scream", "shock", "shake"), A("भूतनी", "bored", "shrug", alpha=.7, aura="blue")]),
        S("living", "night", "भूतनी", "नहीं पागल! कोई वाई-फ़ाई का पासवर्ड बता दे!", "angry", [A("रवि", "shock", "stand"), A("भूतनी", "angry", "tray", alpha=.7, aura="blue", prop="mobile phone")], then=T("trombone", ex={"रवि": "bored"})),
        S("living", "night", "रवि", "पासवर्ड है... एक दो तीन चार पाँच!", "sarcastic", [A("रवि", "bored", "pointup"), A("भूतनी", "happy", "cheeks", alpha=.7, aura="gold")]),
        S("living", "night", "भूतनी", "सौ साल! और मैंने यही नहीं आज़माया!", "sad", [A("रवि", "smirk", "hips"), A("भूतनी", "scream", "shock", "spin", alpha=.7, aura="blue")], then=T("rimshot"))]),
    K_("बिल्ली बनी बॉस 😼", "The Cat Is My Boss", ("ऑफ़िस में नई", "बॉस एक बिल्ली!"), {"बिल्ली": "woman", "अमित": "man", "सीमा": "woman"}, "बिल्ली बॉस चलेगी?", [
        S("office", "day", None, "सोमवार को ऑफ़िस पहुँचे, तो बॉस की कुर्सी पर बिल्ली थी!", "shock", [A("बिल्ली", "smirk", "hips", head="cat face"), A("अमित", "shock", "cheeks")]),
        S("office", "day", "बिल्ली", "म्याऊँ! नया नियम, दिन में तीन बार सोना ज़रूरी है!", "proud", [A("बिल्ली", "proud", "pointup", head="cat face", think="zzz"), A("सीमा", "happy", "cheeks")]),
        S("office", "day", "अमित", "मैडम, ये रिपोर्ट देख लीजिए!", "normal", [A("बिल्ली", "bored", "hips", head="cat face"), A("अमित", "sweet", "tray", prop="page facing up")]),
        S("office", "day", "बिल्ली", "इसे मेज़ से धीरे-धीरे नीचे गिरा दो।", "sneaky", [A("बिल्ली", "smirk", "point", head="cat face"), A("अमित", "shock", "shock")], fall="page facing up", then=T("boing")),
        S("office", "day", "सीमा", "मैडम, क्लाइंट बहुत ग़ुस्से में है!", "scared", [A("बिल्ली", "bored", "chin", head="cat face"), A("सीमा", "scared", "phone", prop="telephone receiver")]),
        S("office", "evening", "बिल्ली", "उसे घूरते रहो, जब तक वो ख़ुद माफ़ी न माँगे!", "sneaky", [A("बिल्ली", "angry", "point", head="cat face")]),
        S("office", "evening", None, "और एक महीने में, कंपनी का मुनाफ़ा दोगुना हो गया!", "excited", [A("सीमा", "happy", "stretch", "jump"), A("बिल्ली", "proud", "hips", head="cat face", meter=M("करोड़", 5, 10)), A("अमित", "happy", "stretch", "jump")], then=T("ding")),
        S("office", "night", "बिल्ली", "अब सब बाहर जाओ... मुझे ये डिब्बा टेस्ट करना है!", "happy", [A("बिल्ली", "happy", "tray", head="cat face", prop="package"), A("अमित", "bored", "shrug")], then=T("rimshot"))]),
    K_("वक़्त रोकने वाली घड़ी ⏰", "The Watch That Stops Time", ("अगर तुम वक़्त", "रोक सको?"), {"आरव": "man", "मम्मी": "woman", "बूढ़ा": "oldman"}, "आप वक़्त कब रोकते?", [
        S("street", "evening", "बूढ़ा", "ये घड़ी वक़्त रोक देती है। पर सोच-समझकर दबाना!", "sneaky", [A("आरव", "shock", "cheeks"), A("बूढ़ा", "smirk", "tray", prop="stopwatch", aura="gold")]),
        S("classroom", "day", "आरव", "पेपर मुश्किल है? वक़्त रोको, आराम से लिखो!", "happy", [A("आरव", "smirk", "tray", prop="stopwatch", aura="blue")], then=T("tick", "रुक गया!")),
        S("metro", "day", "आरव", "भीड़ में सीट चाहिए? वक़्त रोको, बैठ जाओ!", "excited", [A("आरव", "happy", "stretch", "dance", aura="blue")], then=T("tick")),
        S("beach", "evening", "आरव", "छुट्टी ख़त्म ही नहीं होने दूँगा!", "excited", [A("आरव", "happy", "stretch", "jump", prop="stopwatch", aura="blue")]),
        S("bathroom", "night", "आरव", "ये... ये मेरे बाल सफ़ेद कैसे हो गए?", "shock", [A("आरव", "scream", "cheeks", "shake", old=1)], then=T("vineboom")),
        S("street", "night", "बूढ़ा", "दुनिया रुकी थी बेटा, तुम्हारी उम्र नहीं!", "sad", [A("आरव", "scared", "chest", old=1), A("बूढ़ा", "bored", "shrug")]),
        S("living", "night", "मम्मी", "अरे, इतनी जल्दी घर? आ, साथ में खाना खाते हैं।", "sweet", [A("आरव", "sweet", "stand", old=1), A("मम्मी", "sweet", "tray", prop="pot of food")]),
        S("living", "night", "आरव", "बस यही पल है, जहाँ वक़्त रोकना था।", "sad", [A("आरव", "sweet", "chest", aura="gold", old=1), A("मम्मी", "happy", "stand")], fall="red heart", then=T("sparkle"))]),
    K_("डॉक्टर ही मरीज़ बन गया 🩺", "The Doctor's Turn", ("जब डॉक्टर को", "सुई लगनी थी!"), {"डॉक्टर": "man:doctor", "छोटू": "boy", "नर्स": "woman"}, "सुई से डर लगता है?", [
        S("hospital", "day", "डॉक्टर", "अरे छोटू, सुई से डरते हो? बहादुर बनो!", "proud", [A("डॉक्टर", "proud", "tray", prop="syringe"), A("छोटू", "scream", "cheeks")]),
        S("hospital", "day", "छोटू", "आपको लगे तब पता चले!", "angry", [A("डॉक्टर", "happy", "hips"), A("छोटू", "angry", "point")]),
        S("hospital", "day", "नर्स", "डॉक्टर साहब, आज आपका भी टीका है!", "happy", [A("डॉक्टर", "shock", "stand"), A("नर्स", "sweet", "tray", prop="syringe")], then=T("scratch", ex={"डॉक्टर": "scream"})),
        S("hospital", "day", "डॉक्टर", "मेरा? नहीं नहीं, मुझे एक ज़रूरी... ऑपरेशन है!", "scared", [A("डॉक्टर", "scared", "shrug", "shake"), A("नर्स", "bored", "hips")]),
        S("street", "day", None, "और डॉक्टर साहब, अपने ही अस्पताल से भाग निकले!", "excited", [A("डॉक्टर", "scream", "shock", "run")], cam="wide"),
        S("rooftop", "day", "छोटू", "मिल गए! पानी की टंकी के पीछे छुपे हैं!", "excited", [A("डॉक्टर", "scared", "cheeks", "shake"), A("छोटू", "happy", "point", "jump")]),
        S("hospital", "evening", "छोटू", "डरो मत अंकल, बस चींटी जैसा लगेगा!", "sweet", [A("डॉक्टर", "scared", "chest"), A("छोटू", "sweet", "wave")]),
        S("hospital", "evening", "डॉक्टर", "मम्मी!", "scared", [A("डॉक्टर", "scream", "shock", "jump"), A("छोटू", "happy", "hips"), A("नर्स", "smirk", "tray", prop="syringe")], then=T("trombone", ex={"छोटू": "proud"}, do={"डॉक्टर": "fall"})),
        S("hospital", "evening", "छोटू", "लो अंकल, बहादुर बच्चों वाली टॉफ़ी!", "happy", [A("डॉक्टर", "sweet", "cheeks"), A("छोटू", "proud", "tray", prop="candy")])]),
    K_("जंगल में मोबाइल टावर लगा 🦁", "The Jungle Gets Internet", ("जंगल में आया", "इंटरनेट!"), {"शेर": "man", "बंदर": "boy", "हाथी": "man"}, "आप किस जानवर जैसे हो?", [
        S("jungle", "day", None, "जंगल में इंटरनेट आया, और शेर ने शिकार ही छोड़ दिया!", "shock", [A("शेर", "sleepy", "phone", head="lion", prop="mobile phone"), A("बंदर", "shock", "cheeks", head="monkey face")]),
        S("jungle", "day", "बंदर", "महाराज, हिरण सामने से निकल गया!", "excited", [A("शेर", "bored", "phone", head="lion", prop="mobile phone"), A("बंदर", "scream", "point", "jump", head="monkey face", think="deer")]),
        S("jungle", "day", "शेर", "रुको! पहले मेरी दहाड़ वाली रील पूरी होने दो!", "lazy", [A("शेर", "bored", "hips", head="lion")]),
        S("jungle", "day", "हाथी", "और मेरी फ़ोटो में मैं आधा ही आता हूँ!", "sad", [A("हाथी", "scared", "phone", "grow", head="elephant", prop="mobile phone"), A("बंदर", "happy", "hips", head="monkey face")]),
        S("jungle", "evening", "बंदर", "मैं तो सबको टहनी से लाइव दिखाऊँगा!", "excited", [A("बंदर", "happy", "stretch", "dance", head="monkey face", meter=M("देख रहे", 12, 54000))], then=T("ding")),
        S("jungle", "night", None, "तभी तूफ़ान आया, और टावर गिर गया!", "scared", [A("शेर", "scream", "shock", head="lion"), A("हाथी", "scream", "shock", head="elephant")], weather="storm", then=T("thud", "धड़ाम!")),
        S("jungle", "night", "शेर", "अरे... आसमान में इतने तारे कब से हैं?", "shock", [A("शेर", "sweet", "chin", head="lion"), A("बंदर", "sweet", head="monkey face")], fall="star"),
        S("jungle", "night", "हाथी", "हमेशा से थे महाराज, बस नेटवर्क नहीं था... दिमाग़ का!", "funny", [A("शेर", "bored", "stand", head="lion"), A("हाथी", "smirk", "shrug", head="elephant")], then=T("rimshot", ex={"शेर": "shock"}))]),
    K_("हवाई जहाज़ में दादाजी ✈️", "Grandpa's First Flight", ("दादाजी की पहली", "हवाई यात्रा!"), {"दादाजी": "oldman", "मैडम": "woman", "पोता": "man"}, "आपकी पहली उड़ान कैसी थी?", [
        S("airport", "day", None, "दादाजी पहली बार हवाई जहाज़ में बैठने वाले थे!", "excited", [A("दादाजी", "happy", "wave", "enter", prop="luggage"), A("पोता", "sweet")]),
        S("airport", "day", "दादाजी", "बेटा, खिड़की वाली सीट पर रुमाल रख दिया क्या?", "normal", [A("दादाजी", "think", "chin"), A("पोता", "shock", "cheeks")], then=T("scratch", ex={"पोता": "bored"})),
        S("airport", "day", "मैडम", "सर, इस डिब्बे में क्या है?", "normal", [A("दादाजी", "proud", "tray", prop="package"), A("मैडम", "think", "point")]),
        S("airport", "day", "दादाजी", "बीस पराठे, आचार, और पायलट के लिए लड्डू!", "proud", [A("दादाजी", "happy", "stretch"), A("मैडम", "shock", "shock")], then=T("ding", "+लड्डू")),
        S("airport", "day", "मैडम", "सर, जहाज़ में खाना मिलता है!", "sweet", [A("दादाजी", "bored", "hips"), A("मैडम", "sweet", "chest")]),
        S("airport", "day", "दादाजी", "पाँच सौ का एक सैंडविच? इतने में तो गाँव जीम जाए!", "angry", [A("दादाजी", "angry", "point", "shake", meter=M("रुपये", 0, 500)), A("मैडम", "scared", "cheeks")]),
        S("airport", "evening", None, "फिर जहाज़ लेट हुआ, और भूखे सब दादाजी के पास आ गए!", "funny", [A("मैडम", "sweet", "chest"), A("दादाजी", "proud", "tray", prop="pot of food"), A("पोता", "happy", "wave")], card="चार घंटे बाद"),
        S("airport", "evening", "दादाजी", "लाइन से आओ! पराठा फ़्री, लड्डू सिर्फ़ पायलट को!", "excited", [A("मैडम", "happy", "stretch", clones=4), A("दादाजी", "proud", "pointup", aura="gold")], then=T("fanfare"))]),
    K_("आख़िरी इंसान और दरवाज़े की घंटी 🚪", "The Last Man on Earth", ("दुनिया का", "आख़िरी इंसान!"), {"विकी": "man", "आवाज़": "oldwoman"}, "आप अकेले क्या करते?", [
        S("street", "day", None, "एक सुबह विकी उठा, तो दुनिया में कोई नहीं था!", "scared", [A("विकी", "shock", "shock")], cam="wide"),
        S("street", "day", "विकी", "मतलब... आज ऑफ़िस नहीं जाना!", "excited", [A("विकी", "happy", "stretch", "jump")], then=T("fanfare", "आज़ादी!")),
        S("restaurant", "day", "विकी", "सारी मिठाई मेरी! बिल भी नहीं आएगा!", "happy", [A("विकी", "happy", "tray", "dance", prop="doughnut")], fall="doughnut"),
        S("stage", "night", "विकी", "धन्यवाद! धन्यवाद! सबसे अच्छा गायक मैं ही हूँ!", "proud", [A("विकी", "proud", "tray", prop="microphone", aura="gold")]),
        S("stage", "night", "विकी", "कोई... कोई ताली नहीं बजाएगा?", "sad", [A("विकी", "scared", "stand")], cam="wide"),
        S("bedroom", "night", "विकी", "काश... कोई मुझे डाँटने वाला ही आ जाए।", "sad", [A("विकी", "scared", "chest")], then=T("ring", "टिंग टोंग!", ex={"विकी": "shock"})),
        S("living", "night", "आवाज़", "बेटा, सब लोग पिकनिक पर गए हैं! ग्रुप में मैसेज नहीं देखा?", "funny", [A("विकी", "shock", "cheeks"), A("आवाज़", "happy", "wave", "enter")], then=T("vineboom", ex={"विकी": "scream"})),
        S("park", "day", "विकी", "मैंने ग्रुप म्यूट कर रखा था!", "sad", [A("आवाज़", "smirk", "hips"), A("विकी", "scream", "shock")], then=T("trombone", do={"विकी": "fall"}))]),
    K_("झूठ मीटर: सबका झूठ दिखता है 😱", "If You Could See Every Lie", ("सबके सिर पर", "झूठ का नंबर!"), {"मैं": "man", "मम्मी": "woman", "बॉस": "man:boss", "दोस्त": "man"}, "आपका नंबर कितना?", [
        S("bedroom", "day", None, "एक सुबह मैं उठा, तो सबके सिर पर झूठ का नंबर था!", "shock", [A("मैं", "shock", "cheeks"), A("मम्मी", "sweet", "tray", prop="hot beverage", meter=M("झूठ", 312))]),
        S("kitchen", "day", "मम्मी", "बेटा, बस पाँच मिनट में खाना तैयार!", "happy", [A("मैं", "normal"), A("मम्मी", "sweet", "wave", meter=M("झूठ", 312, 313))], then=T("ding", "+1", ex={"मैं": "smirk"})),
        S("office", "day", "बॉस", "अगले महीने सैलरी पक्का बढ़ेगी!", "proud", [A("मैं", "shock", "stand"), A("बॉस", "proud", "pointup", meter=M("झूठ", 48212, 49212))], then=T("vineboom", ex={"मैं": "scream"})),
        S("street", "evening", "मैं", "हेलो? भाई, कहाँ पहुँचा?", "normal", [A("मैं", "think", "phone", prop="mobile phone")]),
        S("bedroom", "evening", "दोस्त", "बस रास्ते में हूँ! दो मिनट!", "lazy", [A("दोस्त", "smirk", "phone", prop="mobile phone", meter=M("झूठ", 5604, 5605))], then=T("ding", "+1")),
        S("living", "evening", "मम्मी", "ये रिश्ते वाली आंटी कह रही हैं, लड़का बिल्कुल सीधा है!", "sneaky", [A("मैं", "shock", "stand"), A("मम्मी", "sweet", "chest", meter=M("झूठ", 313, 813))], then=T("ding", "+500", ex={"मैं": "scared"})),
        S("street", "night", "मैं", "उफ़! इस शहर में एक भी सच्चा इंसान नहीं बचा!", "sad", [A("मैं", "scared", "chest")]),
        S("bathroom", "night", "मैं", "और मेरा नंबर? ज़ीरो! वाह!", "excited", [A("मैं", "happy", "cheeks", meter=M("झूठ", 0))]),
        S("bathroom", "night", "मैं", "मैं तो कभी झूठ नहीं बोलता!", "proud", [A("मैं", "proud", "chest", meter=M("झूठ", 0, 9999999))], then=T("splat", "धमाका!", ex={"मैं": "scream"}, pose={"मैं": "shock"}, do={"मैं": "shake"}))]),
]
