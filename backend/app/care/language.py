"""Understands what a patient says about medicines and symptoms in English, Tamil and Hindi.

Works on typed text or on a speech-to-text transcript, including romanised Tamil/Hindi ("kaalaila saptutu").
It is a lexicon, not a model: every match keeps its position in the sentence, so the interface can show the
patient exactly which words were understood, and anything not found is simply asked as a question.
"""
from dataclasses import dataclass
import re
import unicodedata

FLAGS = re.IGNORECASE


def _n(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def compile_any(*parts: str) -> re.Pattern:
    return re.compile(_n("|".join(parts)), FLAGS)


_c = compile_any


def clean(text: str) -> str:
    return re.sub(r"\s+", " ", _n(text)).strip()


@dataclass
class Span:
    topic: str
    value: str
    start: int
    end: int

    def as_dict(self, text: str) -> dict:
        return {"topic": self.topic, "value": self.value, "start": self.start, "end": self.end, "text": text[self.start:self.end]}


# ---------------------------------------------------------------- numbers

_NUMBER_WORDS = {
    1: ["one", "ஒரு", "ஒன்று", "एक", "oru", "ek"],
    2: ["two", "இரண்டு", "ரெண்டு", "दो", "rendu", "irandu", "do"],
    3: ["three", "மூன்று", "மூணு", "तीन", "moonu", "moondru", "teen"],
    4: ["four", "நான்கு", "நாலு", "चार", "naalu", "chaar", "char"],
    5: ["five", "ஐந்து", "அஞ்சு", "पांच", "पाँच", "anju", "aindhu", "paanch", "panch"],
    6: ["six", "ஆறு", "छह", "छः", "aaru", "chhe"],
    7: ["seven", "ஏழு", "सात", "ezhu", "saat"],
    8: ["eight", "எட்டு", "आठ", "ettu", "aath"],
    9: ["nine", "ஒன்பது", "नौ", "onbadhu", "nau"],
    10: ["ten", "பத்து", "दस", "pathu", "das"],
    14: ["fourteen", "பதினான்கு", "பதினாலு", "चौदह", "chaudah"],
    15: ["fifteen", "பதினைந்து", "பதினஞ்சு", "पंद्रह", "पन्द्रह", "pandrah"],
    20: ["twenty", "இருபது", "बीस", "irubadhu", "bees"],
    30: ["thirty", "முப்பது", "तीस", "muppadhu", "tees"],
    90: ["ninety", "தொண்ணூறு", "नब्बे"],
}
_WORD_TO_NUMBER = {_n(w).lower(): n for n, words in _NUMBER_WORDS.items() for w in words}
_NUM = r"(\d{1,3}|" + "|".join(sorted(_WORD_TO_NUMBER, key=len, reverse=True)) + ")"


def _to_int(token: str) -> int:
    return int(token) if token.isdigit() else _WORD_TO_NUMBER[_n(token).lower()]


# ---------------------------------------------------------------- taking a medicine

SLOT_PATTERNS = {
    "morning": _c(r"mornings?", r"breakfast", r"\bkaa?lai\w*", r"காலை", r"\bsub(a|e)h\b", r"सुबह", r"सवेरे", r"नाश्त"),
    "afternoon": _c(r"afternoons?", r"\bnoon\b", r"\blunch", r"\bmad?h?th?iy\w+", r"மதிய", r"dopahar", r"दोपहर"),
    "evening": _c(r"evenings?", r"\bmaa?lai\w*", r"மாலை", r"சாயங்கால", r"\bsh?aam\b", r"शाम"),
    "night": _c(r"\bnights?", r"bed ?time", r"before (going to )?bed", r"\bdinner", r"\biravu\w*", r"\braa?th?iri\w*", r"இரவ", r"இரவு", r"ராத்திரி", r"\braat\b", r"रात"),
}

_MEAL_EN = r"(?:my |the |a |having |eating |taking )*(?:food|meals?|breakfast|lunch|dinner|tiffin|eating|i eat|i have eaten)"
FOOD_PATTERNS = {
    "empty_stomach": _c(r"(on )?(an )?empty stomach", r"verum vay\w+", r"வெறும்\s*வயிற்\S*", r"khaa?li pet", r"खाली\s*पेट"),
    "after_food": _c(
        rf"after {_MEAL_EN}",
        r"saa?pp?i?tt?[au]\w*( (pinnadi|piragu|apr?am|appuram|apuram))?",
        r"சாப்பிட்ட\S*\s*(பிறகு|பின்|அப்புறம்)\S*", r"சாப்பிட்டு(விட்டு|ட்டு|த்)\S*",
        r"(சாப்பாட்டு|உணவு|உணவிற்)\S*\s*(பிறகு|பின்|அப்புறம்)\S*",
        r"(kha?ane|khana|nashte|bhojan) (ke|khane ke) baad", r"khaa?na kha ?(kar|ke)",
        r"खाना\s+खाने\s+के\s+बाद", r"(खाने|भोजन|नाश्ते)\s+के\s+बाद", r"खाना\s+खा\s*(कर|के)",
    ),
    "before_food": _c(
        rf"before {_MEAL_EN}",
        r"saa?pp?(adu|aadu|ida|idara|idum)\w* mun\w*",
        r"சாப்பிட\S*\s*முன்\S*", r"(சாப்பாட்டு|உணவு|உணவிற்)\S*\s*முன்\S*",
        r"(kha?ane|khana|nashte|bhojan) (se|khane se) peh?le", r"खाना\s+खाने\s+से\s+पहले", r"(खाने|भोजन|नाश्ते)\s+से\s+पहले",
    ),
    "with_food": _c(r"with (my |the |a )?(food|meals?|breakfast|lunch|dinner)", r"(உணவு|சாப்பாட்டு)டன்", r"khaa?ne ke saath", r"खाने\s+के\s+साथ"),
}

_TIMES = r"\s*(?:times?|முறை|வேளை|தடவை|बार|baa?r|velai|murai|thadavai)"
COUNT_PATTERNS = [
    (re.compile(_n(rf"(?<!\w){_NUM}{_TIMES}"), FLAGS), None),
    (_c(r"\bonce\b"), 1),
    (_c(r"\btwice\b"), 2),
    (_c(r"\bthrice\b"), 3),
]

_UNIT_DAYS = [
    (1, r"days?\b|நாள்|நாட்|நாளா|நாளை|दिन|naa?l|naa?tkal|din\b"),
    (7, r"weeks?\b|வார|हफ्त|हफ़्त|सप्ताह|vaaram|haft"),
    (30, r"months?\b|மாத|மாச|महीन|माह|maa?sam|maadh|mahin"),
]
DURATION_PATTERNS = [(mult, re.compile(_n(rf"(?<!\w){_NUM}\s*(?:{unit})\S*"), FLAGS)) for mult, unit in _UNIT_DAYS]

_NEGATION = _c(r"\bnot\b", r"\bnever\b", r"n't\b", r"\bwont\b", r"\bdont\b", r"மாட்டேன்", r"கூடாது", r"இல்லை", r"नहीं", r"\bमत\b", r"\bnahi\b", r"maatten", r"koodadhu")
_FORGET = _c(r"forg[eo]t", r"\bmiss(ed)?\b", r"மறந்", r"भूल", r"छूट", r"marandh", r"bh(oo|u)l")
_DOUBLE = _c(r"\bdouble\b", r"\b(two|2|both)\b", r"இரண்டு", r"ரெண்டு", r"சேர்த்து", r"दो\s*(गोली|गोलियां|गोलियाँ|खुराक|टैबलेट)", r"एक\s*साथ", r"\brendu\b", r"do goli")
_BETTER = _c(r"\b(better|fine|well|okay|ok|cured|normal)\b", r"சரியா", r"குணமா", r"நல்லா", r"நலமா", r"ठीक", r"theek", r"sari ?aa")
_STOP = _c(r"\bstop(ping|ped)?\b", r"\bquit\b", r"நிறுத்", r"விட்டுவி", r"बंद", r"बन्द", r"छोड़", r"niru(th|t)", r"band kar", r"chhod")


def _clauses(text: str) -> list[str]:
    return [c for c in re.split(r"[.!?;\n।]|\bbut\b|ஆனால்|लेकिन", text) if c.strip()]


def hear_instructions(raw: str) -> dict:
    """Pulls out when, how often, with/without food, how long and any dangerous plan from a patient's own words."""
    text = clean(raw)
    spans: list[Span] = []

    food: list[str] = []
    meal_ranges: list[tuple[int, int]] = []
    for value, pat in FOOD_PATTERNS.items():
        for m in pat.finditer(text):
            if any(m.start() < e and m.end() > s for s, e in meal_ranges):
                continue
            meal_ranges.append((m.start(), m.end()))
            if value not in food:
                food.append(value)
            spans.append(Span("food", value, m.start(), m.end()))

    slots: list[str] = []
    for value, pat in SLOT_PATTERNS.items():
        for m in pat.finditer(text):
            if value not in slots:
                slots.append(value)
            # "after breakfast" gives both the food timing and the time of day; highlight it once, as food
            if not any(m.start() < e and m.end() > s for s, e in meal_ranges):
                spans.append(Span("timing", value, m.start(), m.end()))

    times_per_day = None
    for pat, fixed in COUNT_PATTERNS:
        m = pat.search(text)
        if m:
            times_per_day = fixed or _to_int(m.group(1))
            spans.append(Span("count", str(times_per_day), m.start(), m.end()))
            break

    duration_days = None
    for mult, pat in DURATION_PATTERNS:
        for m in pat.finditer(text):
            number = _to_int(m.group(1))
            if number == 1 and mult == 1:
                continue  # "ஒரு நாளைக்கு", "one day" mean "per day", not a one-day course
            duration_days = number * mult
            spans.append(Span("duration", str(duration_days), m.start(), m.end()))
            break
        if duration_days:
            break

    dangers: list[str] = []
    for clause in _clauses(text):
        if _NEGATION.search(clause):
            continue
        for danger, when, what in (("double", _FORGET, _DOUBLE), ("stop", _BETTER, _STOP)):
            a, b = when.search(clause), what.search(clause)
            if not (a and b):
                continue
            dangers.append(danger)
            at = text.find(clause)
            start, end = at + min(a.start(), b.start()), at + max(a.end(), b.end())
            while end < len(text) and text[end] not in " ,.;!?।":
                end += 1  # word endings carry the tense in Tamil; highlight the whole word
            if at >= 0 and not any(s.start < end and s.end > start for s in spans):
                spans.append(Span("danger", danger, start, end))

    spans.sort(key=lambda s: s.start)
    return {
        "text": text,
        "slots": slots,
        "times_per_day": times_per_day,
        "food": food,
        "duration_days": duration_days,
        "dangers": sorted(set(dangers)),
        "spans": [s.as_dict(text) for s in spans],
    }


# ---------------------------------------------------------------- symptoms

SYMPTOMS: dict[str, dict] = {
    "chest_pain": {
        "label": {"en": "Chest pain", "ta": "மார்பு வலி", "hi": "सीने में दर्द"},
        "pat": _c(r"chest (pain|tight\w*|pressure)", r"pain in (my |the )?chest", r"(மார்பு|நெஞ்சு)\s*வலி", r"(மார்பில்|நெஞ்சில்)\s*வலி", r"nenju vali", r"(सीने|छाती)\s*में\s*(\S+\s+)?दर्द", r"(seene|chhati|chati) me(in)? dard"),
    },
    "breathlessness": {
        "label": {"en": "Breathlessness", "ta": "மூச்சுத் திணறல்", "hi": "सांस फूलना"},
        "pat": _c(r"breathless\w*", r"short(ness)? of breath", r"(can'?t|hard to|difficulty|trouble) breath\w*", r"மூச்சு\S*\s*(திணற|வாங்)\S*", r"moochu (thinar|vaang)\w*", r"(सांस|साँस)\s*(फूल\S*|लेने\s*में\s*\S+)", r"saans (phool|lene)\w*"),
    },
    "dizziness": {
        "label": {"en": "Dizziness", "ta": "தலைச்சுற்றல்", "hi": "चक्कर आना"},
        "pat": _c(r"dizz\w+", r"light[- ]?headed\w*", r"giddi\w+", r"தலை\s*(ச்)?\s*சுற்\S*", r"தலை\s*சுத்\S*", r"கிறுகிறு\S*", r"thalai ?(suth|sutr|chutr)\w*", r"चक्कर", r"chakkar"),
    },
    "headache": {
        "label": {"en": "Headache", "ta": "தலைவலி", "hi": "सिरदर्द"},
        "pat": _c(r"head ?aches?", r"migraine", r"தலை\s*வலி\S*", r"thalai ?vali\w*", r"(सिर|सर)\s*(में\s*)?(\S+\s+)?दर्द", r"sir ?(me(in)? )?dard"),
    },
    "fever": {
        "label": {"en": "Fever", "ta": "காய்ச்சல்", "hi": "बुखार"},
        "pat": _c(r"fever\w*", r"high temperature", r"காய்ச்சல்\S*", r"ஜுரம்\S*", r"kaa?i?y?chal\w*", r"juram", r"बुखार", r"बुख़ार", r"bukh?aar?"),
    },
    "cough": {
        "label": {"en": "Cough", "ta": "இருமல்", "hi": "खांसी"},
        "pat": _c(r"cough\w*", r"இருமல்\S*", r"irumal\w*", r"खांसी", r"खाँसी", r"kh?aa?n?si\b"),
    },
    "sore_throat": {
        "label": {"en": "Sore throat", "ta": "தொண்டை வலி", "hi": "गले में खराश"},
        "pat": _c(r"sore throat", r"throat pain", r"தொண்டை\s*(\S+\s+)?(வலி|கரகர)\S*", r"thondai vali", r"गले\s*में\s*(खराश|ख़राश|दर्द)", r"gale me(in)? (kharash|dard)"),
    },
    "runny_nose": {
        "label": {"en": "Runny nose", "ta": "மூக்கு ஒழுகுதல்", "hi": "नाक बहना"},
        "pat": _c(r"runny nose", r"\bcold\b", r"சளி\S*", r"மூக்கு\s*ஒழுக\S*", r"\bsali\b", r"नाक\s*बह\S*", r"ज़ुकाम", r"जुकाम", r"jukh?aam"),
    },
    "vomiting": {
        "label": {"en": "Vomiting", "ta": "வாந்தி", "hi": "उल्टी"},
        "pat": _c(r"vomit\w*", r"throwing up", r"வாந்தி\S*", r"vaa?nthi\w*", r"उल्टी\S*", r"ulti\b"),
    },
    "nausea": {
        "label": {"en": "Nausea", "ta": "குமட்டல்", "hi": "जी मिचलाना"},
        "pat": _c(r"nause\w+", r"feel(ing)? sick", r"குமட்ட\S*", r"kumatt?\w*", r"(जी\s*)?मिचल\S*", r"मतली", r"ji michla\w*"),
    },
    "diarrhoea": {
        "label": {"en": "Loose motion", "ta": "வயிற்றுப்போக்கு", "hi": "दस्त"},
        "pat": _c(r"diarr?h?oe?a", r"loose (motions?|stools?)", r"வயிற்று\s*(ப்)?\s*போக்கு\S*", r"பேதி", r"vayitru ?pokk?u", r"दस्त", r"\bdast\b"),
    },
    "stomach_pain": {
        "label": {"en": "Stomach pain", "ta": "வயிற்று வலி", "hi": "पेट दर्द"},
        "pat": _c(r"(stomach|abdominal|tummy|belly) (pain|ache)", r"stomach ?ache", r"வயிற்று\s*வலி\S*", r"வயிறு\s*வலி\S*", r"வயிற்றில்\s*வலி", r"vayi(tru|ru) vali", r"पेट\s*(में\s*)?(\S+\s+)?दर्द", r"pet (me(in)? )?dard"),
    },
    "swelling": {
        "label": {"en": "Ankle or leg swelling", "ta": "கால் வீக்கம்", "hi": "पैरों में सूजन"},
        "pat": _c(r"swell\w*", r"swollen", r"oedema", r"edema", r"வீக்க\S*", r"வீங்\S*", r"vee(kk|ng)\w*", r"सूजन", r"सूज\S*", r"soojan"),
    },
    "palpitations": {
        "label": {"en": "Fast or pounding heartbeat", "ta": "படபடப்பு", "hi": "धड़कन तेज़ होना"},
        "pat": _c(r"palpitation\w*", r"(heart|pulse) (is )?(racing|pounding|beating fast)", r"படபட\S*", r"padapada\w*", r"धड़कन", r"dhadkan"),
    },
    "flushing": {
        "label": {"en": "Flushing", "ta": "முகம் சிவத்தல்", "hi": "चेहरा लाल होना"},
        "pat": _c(r"flush\w+", r"முகம்\s*சிவ\S*", r"चेहरा\s*लाल"),
    },
    "rash": {
        "label": {"en": "Skin rash", "ta": "தோல் தடிப்பு", "hi": "त्वचा पर चकत्ते"},
        "pat": _c(r"\brash\w*", r"hives", r"\bitch\w*", r"தடிப்பு", r"அரிப்பு\S*", r"arippu", r"चकत्ते", r"खुजली", r"khujli"),
    },
    "muscle_pain": {
        "label": {"en": "Body or muscle pain", "ta": "உடல் வலி", "hi": "बदन दर्द"},
        "pat": _c(r"(muscle|body) ?(pain|aches?)", r"உடம்பு\s*வலி\S*", r"உடல்\s*வலி\S*", r"udambu vali", r"(बदन|शरीर|मांसपेशि\S*)\s*(में\s*)?दर्द", r"badan dard"),
    },
    "fatigue": {
        "label": {"en": "Tiredness", "ta": "சோர்வு", "hi": "थकान"},
        "pat": _c(r"fatigue", r"tired\w*", r"\bweakness", r"சோர்வ\S*", r"சோர்வு", r"அசதி\S*", r"sorv\w+", r"थकान", r"थका\S*", r"कमज़ोरी", r"कमजोरी", r"thakaa?n", r"kamzori"),
    },
    "bleeding": {
        "label": {"en": "Unusual bleeding", "ta": "இரத்தக்கசிவு", "hi": "असामान्य रक्तस्राव"},
        "pat": _c(r"bleed\w*", r"bruis\w*", r"(இரத்த|ரத்த)\S*\s*(கசி|வரு|வடி)\S*", r"இரத்தக்கசிவு\S*", r"खून\s*(बह|आ|निकल)\S*"),
    },
}

_NO_BEFORE = re.compile(r"(\bno|\bnot|\bwithout|n't have|\bnever had)\s+(any\s+)?$", FLAGS)
_NO_AFTER = re.compile(_n(r"^\s*(\S+\s+)?(இல்லை|இல்ல\b|illai|नहीं|nahi)"), FLAGS)

_SEVERITY_WORDS = [
    (8, _c(r"severe\w*", r"unbearable", r"terribl\w+", r"worst", r"கடுமை\S*", r"தாங்க\s*முடிய\S*", r"असहनीय", r"बर्दाश्त")),
    (7, _c(r"very (bad|strong|much)", r"a lot", r"\bbad(ly)?\b", r"ரொம்ப", r"மிகவும்", r"அதிக\S*", r"romba", r"बहुत", r"तेज़", r"तेज\b", r"ज़्यादा", r"bahut", r"\btez\b")),
    (5, _c(r"moderate\w*", r"medium", r"மிதமா\S*")),
    (3, _c(r"\bmild\w*", r"slight\w*", r"a (little|bit)", r"லேசா\S*", r"கொஞ்ச\S*", r"lesaa?\w*", r"konjam", r"हल्क\S*", r"थोड़\S*", r"halk\w*", r"thod\w*")),
]
_SEVERITY_NUMBER = [
    re.compile(r"\b(10|\d)\s*(?:/|out of|on)\s*10\b", FLAGS),
    re.compile(_n(r"\b10\s*(?:க்கு|ல்|-க்கு|में\s*से|me(?:in)?\s*se)\s*(10|\d)\b"), FLAGS),
]
_TEMP = re.compile(_n(r"(\d{2,3}(?:\.\d+)?)\s*(°|degrees?|deg\b|டிகிரி|डिग्री|digri|f\b|c\b)?"), FLAGS)
_ONSET_WORDS = [
    (2, _c(r"day before yesterday", r"முந்தாநாள்\S*", r"முந்தாநேத்து", r"परसों")),
    (1, _c(r"yesterday", r"last night", r"நேற்\S*", r"நேத்து\S*", r"neth?u\w*", r"netru", r"कल\s*(से|रात|सुबह|शाम)", r"kal se")),
    (0, _c(r"today", r"this morning", r"just now", r"இன்று\S*", r"இன்னை\S*", r"இப்போ\S*", r"innaiku", r"आज", r"अभी", r"\baaj\b")),
]


def find_symptoms(raw: str) -> list[str]:
    """Canonical symptom keys mentioned in any of the three languages (used on patient logs and side-effect text)."""
    text = clean(raw)
    return [key for key, spec in SYMPTOMS.items() if spec["pat"].search(text)]


def hear_check_in(raw: str) -> dict:
    """Turns "since yesterday I feel very dizzy, 6 out of 10" into a symptom entry the patient can confirm."""
    text = clean(raw)
    spans: list[Span] = []
    found: list[tuple[int, str]] = []
    for key, spec in SYMPTOMS.items():
        for m in spec["pat"].finditer(text):
            if _NO_BEFORE.search(text[: m.start()]) or _NO_AFTER.search(text[m.end():]):
                continue
            found.append((m.start(), key))
            spans.append(Span("symptom", key, m.start(), m.end()))
            break
    found.sort()

    severity, severity_source = None, None
    for pat in _SEVERITY_NUMBER:
        m = pat.search(text)
        if m:
            severity, severity_source = int(m.group(1)), "number"
            spans.append(Span("severity", str(severity), m.start(), m.end()))
            break
    if severity is None:
        for value, pat in _SEVERITY_WORDS:
            m = pat.search(text)
            if m:
                severity, severity_source = value, "word"
                spans.append(Span("severity", str(value), m.start(), m.end()))
                break

    onset_days = None
    for mult, pat in DURATION_PATTERNS:
        m = pat.search(text)
        if m:
            onset_days = min(_to_int(m.group(1)) * mult, 365)
            spans.append(Span("onset", str(onset_days), m.start(), m.end()))
            break
    if onset_days is None:
        for value, pat in _ONSET_WORDS:
            m = pat.search(text)
            if m:
                onset_days = value
                spans.append(Span("onset", str(value), m.start(), m.end()))
                break

    temperature_c = None
    for m in _TEMP.finditer(text):
        if any(m.start() < s.end and m.end() > s.start for s in spans if s.topic in ("onset", "severity")):
            continue
        value, marked = float(m.group(1)), bool(m.group(2)) or "." in m.group(1)
        if marked and 94 <= value <= 108:
            temperature_c = round((value - 32) * 5 / 9, 1)
        elif marked and 34 <= value <= 43:
            temperature_c = value
        if temperature_c is not None:
            spans.append(Span("temperature", str(temperature_c), m.start(), m.end()))
            break

    spans.sort(key=lambda s: s.start)
    return {
        "text": text,
        "symptoms": [{"key": k, "label": SYMPTOMS[k]["label"]} for _, k in found],
        "severity": severity,
        "severity_source": severity_source,
        "onset_days_ago": onset_days,
        "temperature_c": temperature_c,
        "spans": [s.as_dict(text) for s in spans],
    }
