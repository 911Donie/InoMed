"""Say-it-back: checks whether a patient understood a prescription, the way a good nurse does.

1. The patient says in their own words how they will take the medicine (any of three languages).
2. What they said is compared with the prescription.
3. Only what was missing, unclear or wrong is asked as a question.
4. A wrong answer is taught again straight away, then asked again (teach, re-check).

Nothing here guesses: the expected answers come from the structured prescription the doctor signed.
"""
import random

from app.care.remedies import classes_of, display_drug

MAX_ATTEMPTS = 2
CRITICAL = {"missed_dose", "stopping"}
LANGS = ("en", "ta", "hi")

SLOT_TEXT = {
    "morning": {"en": "morning", "ta": "காலை", "hi": "सुबह"},
    "afternoon": {"en": "afternoon", "ta": "மதியம்", "hi": "दोपहर"},
    "evening": {"en": "evening", "ta": "மாலை", "hi": "शाम"},
    "night": {"en": "night", "ta": "இரவு", "hi": "रात"},
}
FOOD_TEXT = {
    "after_food": {"en": "After food", "ta": "சாப்பிட்ட பிறகு", "hi": "खाने के बाद"},
    "before_food": {"en": "Before food", "ta": "சாப்பிடும் முன்", "hi": "खाने से पहले"},
    "with_food": {"en": "With food", "ta": "உணவுடன்", "hi": "खाने के साथ"},
    "empty_stomach": {"en": "On an empty stomach", "ta": "வெறும் வயிற்றில்", "hi": "खाली पेट"},
    "any": {"en": "It does not matter", "ta": "எப்போது வேண்டுமானாலும்", "hi": "कभी भी, फ़र्क नहीं पड़ता"},
}
PURPOSE_TEXT = {
    "antihypertensive": {"en": "To control blood pressure", "ta": "இரத்த அழுத்தத்தைக் கட்டுப்படுத்த", "hi": "रक्तचाप काबू में रखने के लिए"},
    "antidiabetic": {"en": "To control blood sugar", "ta": "இரத்தச் சர்க்கரையைக் கட்டுப்படுத்த", "hi": "ब्लड शुगर काबू में रखने के लिए"},
    "statin": {"en": "To lower cholesterol", "ta": "கொழுப்பைக் குறைக்க", "hi": "कोलेस्ट्रॉल कम करने के लिए"},
    "infection": {"en": "To treat an infection", "ta": "நோய்த்தொற்றைக் குணப்படுத்த", "hi": "संक्रमण ठीक करने के लिए"},
    "pain": {"en": "To relieve pain or fever", "ta": "வலி அல்லது காய்ச்சலைக் குறைக்க", "hi": "दर्द या बुखार कम करने के लिए"},
    "clots": {"en": "To prevent blood clots", "ta": "இரத்தம் உறைவதைத் தடுக்க", "hi": "खून के थक्के रोकने के लिए"},
    "acidity": {"en": "To reduce stomach acid", "ta": "வயிற்று அமிலத்தைக் குறைக்க", "hi": "पेट का एसिड कम करने के लिए"},
    "thyroid": {"en": "To balance the thyroid", "ta": "தைராய்டைச் சீராக்க", "hi": "थायरॉइड संतुलित रखने के लिए"},
    "allergy": {"en": "To calm an allergy", "ta": "ஒவ்வாமையைத் தணிக்க", "hi": "एलर्जी कम करने के लिए"},
    "asthma": {"en": "To open the airways", "ta": "சுவாசப் பாதையைத் திறக்க", "hi": "सांस की नली खोलने के लिए"},
}
_PURPOSE_OF_CLASS = {
    "antihypertensive": "antihypertensive", "ace_inhibitor": "antihypertensive", "antidiabetic": "antidiabetic", "statin": "statin",
    "penicillin": "infection", "other_antibiotic": "infection", "nsaid": "pain", "paracetamol": "pain", "anticoagulant": "clots",
    "antiplatelet": "clots", "acidity": "acidity", "thyroid": "thyroid", "allergy": "allergy", "asthma": "asthma",
}

QUESTION_TEXT = {
    "purpose": {"en": "What is {drug} for?", "ta": "{drug} எதற்காக?", "hi": "{drug} किस लिए है?"},
    "timing": {"en": "When will you take {drug}?", "ta": "{drug} எப்போது எடுப்பீர்கள்?", "hi": "{drug} कब लेंगे?"},
    "food": {"en": "Will you take {drug} before or after food?", "ta": "{drug} சாப்பாட்டுக்கு முன்பா, பிறகா?", "hi": "{drug} खाने से पहले लेंगे या बाद में?"},
    "duration": {"en": "How long will you take {drug}?", "ta": "{drug} எத்தனை நாட்கள் எடுப்பீர்கள்?", "hi": "{drug} कितने दिन लेंगे?"},
    "missed_dose": {
        "en": "You forgot one dose of {drug}, and now it is time for the next one. What will you do?",
        "ta": "{drug} ஒரு வேளை மறந்துவிட்டீர்கள்; இப்போது அடுத்த வேளைக்கான நேரம். என்ன செய்வீர்கள்?",
        "hi": "{drug} की एक खुराक भूल गए और अब अगली का समय है। क्या करेंगे?",
    },
    "stopping": {
        "en": "After a few days you feel completely well. What will you do with {drug}?",
        "ta": "சில நாட்களில் முழுமையாக நலமாகிவிட்டீர்கள். {drug} ஐ என்ன செய்வீர்கள்?",
        "hi": "कुछ दिनों में आप बिल्कुल ठीक महसूस करते हैं। {drug} का क्या करेंगे?",
    },
}
MISSED_OPTIONS = {
    "skip": {"en": "Leave the missed one and take only this dose", "ta": "மறந்ததை விட்டுவிட்டு இந்த வேளையை மட்டும் எடுப்பேன்", "hi": "छूटी खुराक छोड़कर सिर्फ़ अभी वाली लेना"},
    "double": {"en": "Take two together to catch up", "ta": "ஈடுகட்ட இரண்டையும் சேர்த்து எடுப்பேன்", "hi": "कमी पूरी करने के लिए दो एक साथ लेना"},
    "stop": {"en": "Stop the medicine, the course is broken", "ta": "இடைவெளி விட்டதால் மருந்தை நிறுத்துவேன்", "hi": "बीच में टूट गया, इसलिए दवा बंद कर देना"},
}
STOPPING_OPTIONS = {
    "continue": {"en": "Keep taking it, and ask my doctor before any change", "ta": "தொடர்ந்து எடுப்பேன்; மாற்றும் முன் மருத்துவரிடம் கேட்பேன்", "hi": "लेते रहना और बदलने से पहले डॉक्टर से पूछना"},
    "stop": {"en": "Stop it, because I am well now", "ta": "நலமாகிவிட்டதால் நிறுத்துவேன்", "hi": "ठीक हो गए, इसलिए बंद कर देना"},
    "half": {"en": "Take it only on days I feel unwell", "ta": "உடல்நலம் சரியில்லாத நாட்களில் மட்டும் எடுப்பேன்", "hi": "सिर्फ़ तबीयत ख़राब होने पर लेना"},
}
UNTIL_BETTER = {"en": "Only until I feel better", "ta": "உடல் சரியாகும் வரை மட்டும்", "hi": "सिर्फ़ ठीक लगने तक"}


def _days(n: int) -> dict:
    return {"en": f"{n} days", "ta": f"{n} நாட்கள்", "hi": f"{n} दिन"}


def _slots(slots: list[str]) -> dict:
    glue = {"en": ", ", "ta": ", ", "hi": ", "}
    text = {lang: glue[lang].join(SLOT_TEXT[s][lang] for s in slots) for lang in LANGS}
    text["en"] = text["en"][0].upper() + text["en"][1:]
    return text


def _low(text: str) -> str:
    return text[0].lower() + text[1:]


def is_as_needed(frequency: str) -> bool:
    f = (frequency or "").lower()
    return any(k in f for k in ("as needed", "if needed", "when needed", "prn", "sos"))


def expected_from(item, slots: list[str]) -> dict:
    """The ground truth for one prescription line. Topics that the prescription does not settle are left out."""
    expected: dict = {}
    classes = classes_of(item.medication_name)
    purpose = next((p for c, p in _PURPOSE_OF_CLASS.items() if c in classes), None)
    regular = not is_as_needed(item.frequency)
    if purpose:
        expected["purpose"] = purpose
    if regular:
        expected["timing"] = slots
    if item.food_timing and item.food_timing != "any":
        expected["food"] = item.food_timing
    if regular:
        expected["duration"] = item.duration_days
        expected["missed_dose"] = "skip"
        expected["stopping"] = "continue"
    return expected


_FOOD_ALIKE = {
    "before_food": {"before_food", "empty_stomach"},
    "empty_stomach": {"empty_stomach", "before_food"},
    "after_food": {"after_food", "with_food"},
    "with_food": {"with_food", "after_food"},
}


def compare(expected: dict, heard: dict) -> dict[str, dict]:
    """Compares the patient's own words with the prescription. Topics that were not mentioned are not judged."""
    out: dict[str, dict] = {}
    if "timing" in expected:
        want, count = expected["timing"], heard["times_per_day"]
        count_ok = count in (None, len(want))
        if heard["slots"]:
            out["timing"] = {"ok": set(heard["slots"]) == set(want) and count_ok, "said": "+".join(heard["slots"])}
        elif not count_ok:
            out["timing"] = {"ok": False, "said": f"{count}x"}
    if "food" in expected and len(heard["food"]) == 1:
        out["food"] = {"ok": heard["food"][0] in _FOOD_ALIKE[expected["food"]], "said": heard["food"][0]}
    if "duration" in expected and heard["duration_days"]:
        out["duration"] = {"ok": heard["duration_days"] == expected["duration"], "said": str(heard["duration_days"])}
    if "missed_dose" in expected and "double" in heard["dangers"]:
        out["missed_dose"] = {"ok": False, "said": "double"}
    if "stopping" in expected and "stop" in heard["dangers"]:
        out["stopping"] = {"ok": False, "said": "stop"}
    return out


def build_question(topic: str, expected: dict, drug: str, seed: str) -> dict:
    """A multiple-choice question. The right option is never marked; grading happens on the server only."""
    value = expected[topic]
    rng = random.Random(f"{seed}:{topic}")
    if topic == "timing":
        right = "+".join(value)
        pool = [["morning"], ["night"], ["morning", "night"], ["morning", "afternoon", "night"], ["afternoon"]]
        others = [p for p in pool if "+".join(p) != right][:3]
        options = {"+".join(p): _slots(p) for p in [value, *others]}
    elif topic == "food":
        opposite = "before_food" if value in ("after_food", "with_food") else "after_food"
        options = {k: FOOD_TEXT[k] for k in (value, opposite, "any")}
    elif topic == "duration":
        shorter = value // 3 if value > 3 else value + 4
        options = {str(d): _days(d) for d in (value, shorter, value * 2)}
        options["until_better"] = UNTIL_BETTER
    elif topic == "purpose":
        others = [k for k in ("antihypertensive", "antidiabetic", "infection", "pain") if k != value]
        options = {k: PURPOSE_TEXT[k] for k in (value, *others[:2])}
    else:
        options = dict(MISSED_OPTIONS if topic == "missed_dose" else STOPPING_OPTIONS)
    items = [{"id": k, "label": v} for k, v in options.items()]
    rng.shuffle(items)
    return {"topic": topic, "critical": topic in CRITICAL, "question": {k: v.format(drug=drug) for k, v in QUESTION_TEXT[topic].items()}, "options": items}


def right_option(topic: str, expected: dict) -> str:
    value = expected[topic]
    return "+".join(value) if topic == "timing" else str(value)


def teach(topic: str, expected: dict, drug: str) -> dict:
    """The correction, in plain words, ready to be read aloud."""
    value = expected[topic]
    if topic == "timing":
        s, n = _slots(value), len(value)
        return {
            "en": f"Take {drug} {'once' if n == 1 else f'{n} times'} a day: {_low(s['en'])}.",
            "ta": f"{drug} ஒரு நாளைக்கு {n} வேளை: {s['ta']}.",
            "hi": f"{drug} दिन में {n} बार लें: {s['hi']}।",
        }
    if topic == "food":
        f = FOOD_TEXT[value]
        return {"en": f"Take {drug} {_low(f['en'])}.", "ta": f"{drug} ஐ {f['ta']} எடுக்கவும்.", "hi": f"{drug} {f['hi']} लें।"}
    if topic == "duration":
        d = _days(value)
        return {
            "en": f"Your doctor wrote {d['en']} of {drug}. Take it for the full time.",
            "ta": f"மருத்துவர் {drug} மருந்தை {d['ta']} எழுதியுள்ளார். முழுக் காலமும் எடுக்கவும்.",
            "hi": f"डॉक्टर ने {drug} {d['hi']} के लिए लिखी है। पूरे समय लें।",
        }
    if topic == "purpose":
        p = PURPOSE_TEXT[value]
        return {"en": f"{drug} is there {_low(p['en'])}.", "ta": f"{drug} {p['ta']} தரப்படுகிறது.", "hi": f"{drug} {p['hi']} दी गई है।"}
    if topic == "missed_dose":
        return {
            "en": f"Never take two doses of {drug} together. Leave the missed one and carry on as usual.",
            "ta": f"{drug} இரண்டு வேளையை ஒருபோதும் சேர்த்து எடுக்க வேண்டாம். மறந்ததை விட்டுவிட்டு வழக்கம்போல் தொடரவும்.",
            "hi": f"{drug} की दो खुराक कभी एक साथ न लें। छूटी हुई छोड़ दें और रोज़ की तरह लेते रहें।",
        }
    return {
        "en": f"Feeling well can mean {drug} is working. Do not stop it on your own; ask your doctor first.",
        "ta": f"நலமாக இருப்பது {drug} வேலை செய்வதால் இருக்கலாம். நீங்களாக நிறுத்த வேண்டாம்; முதலில் மருத்துவரிடம் கேளுங்கள்.",
        "hi": f"ठीक महसूस होना {drug} के असर से हो सकता है। अपने आप बंद न करें; पहले डॉक्टर से पूछें।",
    }


def describe_answer(topic: str, said: str | None) -> dict | None:
    """Readable version of what the patient said or picked, for the doctor."""
    if not said:
        return None
    if topic == "timing":
        if said.endswith("x"):
            n = said[:-1]
            return {"en": f"{n} times a day", "ta": f"ஒரு நாளைக்கு {n} வேளை", "hi": f"दिन में {n} बार"}
        return _slots(said.split("+"))
    if topic == "food":
        return FOOD_TEXT.get(said)
    if topic == "duration":
        return _days(int(said)) if said.isdigit() else UNTIL_BETTER
    return {"purpose": PURPOSE_TEXT, "missed_dose": MISSED_OPTIONS, "stopping": STOPPING_OPTIONS}[topic].get(said)


def instruction_sentence(item, slots: list[str]) -> dict:
    """The whole prescription line in plain sentences, used for the read-aloud button."""
    drug = display_drug(item.medication_name)
    expected = expected_from(item, slots)
    parts = [teach(t, expected, drug) for t in ("purpose", "timing", "food", "duration") if t in expected]
    return {lang: " ".join(p[lang] for p in parts) for lang in LANGS}


def record(results: dict, topic: str, ok: bool, said: str | None, via: str) -> dict:
    """Pure state step. Outcomes: understood (first try), retaught (right after teaching), needs_help (still wrong)."""
    prev = results.get(topic)
    attempts = (prev["attempts"] if prev else 0) + 1
    if ok:
        status = "understood" if attempts == 1 else "retaught"
    else:
        status = "needs_help" if attempts >= MAX_ATTEMPTS else "reteach"
    return {
        **results,
        topic: {"status": status, "attempts": attempts, "first_said": prev["first_said"] if prev else said, "via": prev["via"] if prev else via},
    }


def is_settled(result: dict | None) -> bool:
    return bool(result) and result["status"] in ("understood", "retaught", "needs_help")


def summarise(results: dict, expected: dict) -> dict:
    status = {t: results.get(t, {}).get("status") for t in expected}
    total = len(status)
    first = sum(1 for s in status.values() if s == "understood")
    final = sum(1 for s in status.values() if s in ("understood", "retaught"))
    risky = [t for t, s in status.items() if s == "needs_help" or (t in CRITICAL and s == "retaught")]
    return {
        "first_try_percent": round(100 * first / total) if total else None,
        "final_percent": round(100 * final / total) if total else None,
        "needs_attention": bool(risky),
        "risky_topics": risky,
    }
