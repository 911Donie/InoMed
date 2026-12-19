"""Practising the explanation: the doctor explains a draft prescription to a simulated version of this patient.

What was covered and what contradicts the prescription is always decided here, by rules. An AI engine, when one is
on, lets the simulated patient answer freely instead of from these sentences.
"""
import re

from app.care import instructions
from app.care.language import _BETTER, _FORGET, _STOP, clean, compile_any, hear_instructions

LANGS = ("en", "ta", "hi")
_CONTINUE = compile_any(r"\b(keep|continue|carry on|every day|ask me|check with me)\b", r"தொடர்", r"जारी", r"लेते रह")
_PURPOSE = {
    "antihypertensive": compile_any(r"pressure", r"\bbp\b", r"அழுத்த", r"प्रेशर", r"रक्तचाप"),
    "antidiabetic": compile_any(r"sugar", r"diabet", r"சர்க்கரை", r"शुगर", r"मधुमेह"),
    "statin": compile_any(r"cholesterol", r"கொழுப்பு", r"कोलेस्ट्रॉल"),
    "infection": compile_any(r"infection", r"தொற்று", r"संक्रमण"),
    "pain": compile_any(r"\bpain\b", r"\bache", r"வலி", r"दर्द"),
}
_ANY_PURPOSE = compile_any(r"\b(for your|because|helps?|to (treat|control|prevent|lower|keep))\b", r"க்காக", r"के लिए")
HARD_WORDS = [
    "BD", "OD", "TDS", "HS", "PRN", "SOS", "hypertension", "hypotension", "hyperglycaemia", "hyperglycemia", "hypoglycaemia", "hypoglycemia",
    "postprandial", "preprandial", "renal", "hepatic", "prophylaxis", "adherence", "compliance", "titrate", "contraindicated", "adverse",
    "orally", "chronic", "asymptomatic", "comorbidity", "anticoagulant", "lipid", "regimen", "antihypertensive", "antidiabetic", "hypoglycaemic",
    "diuretic", "analgesic", "antipyretic", "oedema", "edema",
]

_SAY = {
    "start": {"en": "So for {drug}:", "ta": "அப்போ {drug}:", "hi": "तो {drug}:"},
    "nothing": {"en": "Sorry, I did not catch when or how to take it.", "ta": "மன்னிக்கவும், எப்போது, எப்படி எடுப்பது என்று புரியவில்லை.", "hi": "माफ़ कीजिए, कब और कैसे लेनी है, यह समझ नहीं आया।"},
    "timing": {"en": "When in the day do I take it?", "ta": "ஒரு நாளில் எப்போது எடுக்கணும்?", "hi": "दिन में कब लेनी है?"},
    "food": {"en": "Before food or after?", "ta": "சாப்பிடும் முன்பா, பிறகா?", "hi": "खाने से पहले या बाद में?"},
    "duration": {"en": "For how many days?", "ta": "எத்தனை நாட்களுக்கு?", "hi": "कितने दिन तक?"},
    "missed_dose": {"en": "If I forget one, should I take two?", "ta": "ஒன்றை மறந்துவிட்டால் இரண்டு எடுக்கலாமா?", "hi": "एक भूल जाऊँ तो क्या दो ले लूँ?"},
    "stopping": {"en": "When I feel fine I can stop, right?", "ta": "நல்லாயிட்டா நிறுத்திடலாம் இல்லையா?", "hi": "ठीक लगे तो बंद कर सकते हैं ना?"},
    "purpose": {"en": "What is this tablet for?", "ta": "இந்த மாத்திரை எதுக்கு?", "hi": "यह गोली किसलिए है?"},
}
_OBJECT = {
    "away": {"en": "But I am at work then, and I cannot take it there.", "ta": "ஆனால் அப்போது வேலையில் இருப்பேன்; அங்கே எடுக்க முடியாது.", "hi": "पर वह मेरे काम का समय है, वहाँ दवा नहीं ले सकते।"},
    "asleep": {"en": "But I am asleep at that time.", "ta": "ஆனால் அது நான் தூங்கும் நேரம்.", "hi": "पर वह तो मेरे सोने का समय है।"},
    "no_meal": {"en": "But I do not usually eat then.", "ta": "ஆனால் அந்த வேளை நான் பொதுவாகச் சாப்பிடுவதில்லை.", "hi": "पर उस समय आमतौर पर मेरा खाना नहीं होता।"},
    "meal_elsewhere": {"en": "But I eat at a different time.", "ta": "ஆனால் நான் வேறு நேரத்தில் சாப்பிடுவேன்.", "hi": "पर मेरे खाने का समय अलग है।"},
    "fast": {"en": "What do I do on the days I fast?", "ta": "நோன்பு இருக்கும் நாட்களில் என்ன செய்வது?", "hi": "उपवास के दिनों में क्या करना है?"},
    "tea": {"en": "I have tea around then. Is that all right?", "ta": "அந்த நேரத்தில் டீ குடிப்பேன். பரவாயில்லையா?", "hi": "वह मेरी चाय का समय है। ठीक है?"},
    "apart": {"en": "Can I take it together with my other tablet?", "ta": "என் இன்னொரு மாத்திரையுடன் சேர்த்து எடுக்கலாமா?", "hi": "क्या इसे दूसरी गोली के साथ ले सकते हैं?"},
}
_OBJECT["no_meal_low_sugar"], _OBJECT["fast_low_sugar"] = _OBJECT["no_meal"], _OBJECT["fast"]
_ASK_ORDER = ("timing", "food", "missed_dose", "stopping", "duration", "purpose")


def check(expected: dict, said: str) -> dict:
    """Each topic of the prescription: covered | missing | wrong, plus words a patient may not know."""
    text = clean(said)
    heard = hear_instructions(text)
    compared = instructions.compare(expected, heard)
    covers = {
        "timing": bool(heard["slots"]),
        "food": bool(heard["food"]),
        "duration": bool(heard["duration_days"]),
        "missed_dose": bool(_FORGET.search(text)),
        "stopping": bool(_STOP.search(text) or (_BETTER.search(text) and _CONTINUE.search(text))),
        "purpose": bool(_PURPOSE.get(expected.get("purpose"), _ANY_PURPOSE).search(text)),
    }
    topics = {}
    for topic in expected:
        wrong = topic in compared and not compared[topic]["ok"]
        topics[topic] = "wrong" if wrong else "covered" if covers[topic] else "missing"
    hard = [w for w in HARD_WORDS if re.search(rf"(?<!\w){re.escape(w)}(?!\w)", text, 0 if w.isupper() else re.IGNORECASE)]
    return {"heard": heard, "topics": topics, "hard_words": hard}


def simulated_reply(checked: dict, drug: str, findings: list[dict]) -> dict:
    """What the patient might say back, put together from what was heard, what was left out and their own day."""
    heard, topics = checked["heard"], checked["topics"]
    question = next((t for t in _ASK_ORDER if topics.get(t) == "missing"), None)
    objection = next((f["code"] for f in findings if f["code"] in _OBJECT), None)
    out = {}
    for lang in LANGS:
        parts = []
        if heard["slots"]:
            parts.append(", ".join(instructions.SLOT_TEXT[s][lang] for s in instructions.SLOT_TEXT if s in heard["slots"]))
        if heard["food"]:
            food = instructions.FOOD_TEXT[heard["food"][0]][lang]
            parts.append(food[0].lower() + food[1:])
        if heard["duration_days"]:
            parts.append(instructions._days(heard["duration_days"])[lang])
        if not parts:
            out[lang] = _SAY["nothing"][lang]
            continue
        said = f"{_SAY['start'][lang].format(drug=drug)} {', '.join(parts)}{'।' if lang == 'hi' else '.'}"
        if objection and heard["slots"]:
            said += " " + _OBJECT[objection][lang]
        if question:
            said += " " + _SAY[question][lang]
        out[lang] = said
    return out
