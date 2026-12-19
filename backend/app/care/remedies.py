"""Remedy Guard: checks home remedies, medicines and allergies against each other.

The list is short on purpose. Each rule carries its own source and an honest evidence grade, and anything that
is not on the list is reported as "not on our list", never as "safe".
"""
import re

from app.care.language import clean, compile_any as _c

SEVERITY_RANK = {"info": 0, "caution": 1, "avoid": 2, "stop": 3}

DRUG_CLASSES = {
    "ace_inhibitor": ["enalapril", "ramipril", "lisinopril", "perindopril", "captopril"],
    "antihypertensive": [
        "amlodipine", "telmisartan", "losartan", "olmesartan", "valsartan", "enalapril", "ramipril", "lisinopril", "perindopril",
        "captopril", "atenolol", "metoprolol", "bisoprolol", "carvedilol", "hydrochlorothiazide", "chlorthalidone", "indapamide",
        "cilnidipine", "nifedipine",
    ],
    "antidiabetic": [
        "metformin", "glimepiride", "gliclazide", "glibenclamide", "glyburide", "glipizide", "sitagliptin", "vildagliptin",
        "teneligliptin", "dapagliflozin", "empagliflozin", "pioglitazone", "voglibose", "insulin",
    ],
    "anticoagulant": ["warfarin", "acenocoumarol", "acitrom", "rivaroxaban", "apixaban", "dabigatran"],
    "antiplatelet": ["aspirin", "ecosprin", "clopidogrel", "ticagrelor", "prasugrel"],
    "nsaid": ["ibuprofen", "brufen", "combiflam", "diclofenac", "aceclofenac", "naproxen", "ketorolac", "mefenamic", "etoricoxib", "piroxicam"],
    "penicillin": ["penicillin", "amoxicillin", "amoxycillin", "ampicillin", "augmentin", "amoxyclav", "piperacillin", "cloxacillin"],
    "paracetamol": ["paracetamol", "acetaminophen", "dolo", "crocin", "calpol", "combiflam"],
    "other_antibiotic": ["azithromycin", "ciprofloxacin", "levofloxacin", "cefixime", "cefuroxime", "ceftriaxone", "doxycycline", "metronidazole", "nitrofurantoin"],
    "statin": ["atorvastatin", "rosuvastatin", "simvastatin"],
    "acidity": ["pantoprazole", "omeprazole", "rabeprazole", "esomeprazole", "famotidine", "ranitidine"],
    "thyroid": ["levothyroxine", "thyroxine", "thyronorm", "eltroxin"],
    "allergy": ["cetirizine", "levocetirizine", "loratadine", "fexofenadine"],
    "asthma": ["salbutamol", "budesonide", "formoterol", "montelukast"],
    "iron": ["ferrous", "ferric", "orofer"],
    "calcium": ["calcium carbonate", "calcium citrate", "shelcal"],
    "diuretic": ["hydrochlorothiazide", "chlorthalidone", "indapamide", "furosemide", "torsemide", "spironolactone"],
    "lowers_sugar_without_food": ["glimepiride", "gliclazide", "glibenclamide", "glyburide", "glipizide", "insulin"],
}

REMEDIES: dict[str, dict] = {
    "liquorice": {
        "label": {"en": "Liquorice (athimadhuram, mulethi)", "ta": "அதிமதுரம்", "hi": "मुलेठी"},
        "pat": _c(r"li[qc]u?orice", r"licorice", r"ath?i ?math?dh?uram", r"athimadhuram", r"mulethi", r"yashtimadhu", r"அதிமதுர\S*", r"मुलेठी", r"यष्टिमधु"),
    },
    "bitter_gourd": {
        "label": {"en": "Bitter gourd juice (karela, pavakkai)", "ta": "பாகற்காய் சாறு", "hi": "करेले का रस"},
        "pat": _c(r"bitter (gourd|melon)", r"karela", r"paa?va[kg]k?ai", r"pagarkai", r"பாகற்\S*", r"பாவக்\S*", r"करेल\S*"),
    },
    "fenugreek": {
        "label": {"en": "Fenugreek (vendhayam, methi)", "ta": "வெந்தயம்", "hi": "मेथी"},
        "pat": _c(r"fenugreek", r"vendh?ayam", r"\bmeth?i\b", r"வெந்தய\S*", r"मेथी\S*"),
    },
    "garlic": {
        "label": {"en": "Garlic (poondu, lahsun)", "ta": "பூண்டு", "hi": "लहसुन"},
        "pat": _c(r"garlic", r"poondu", r"lahsu?n", r"பூண்டு\S*", r"लहसुन"),
    },
    "turmeric": {
        "label": {"en": "Turmeric or curcumin (manjal, haldi)", "ta": "மஞ்சள்", "hi": "हल्दी"},
        "pat": _c(r"turmeric", r"curcumin", r"\bmanjal\b", r"\bhaldi\b", r"மஞ்சள்\S*", r"हल्दी"),
    },
    "ginkgo": {"label": {"en": "Ginkgo", "ta": "ஜின்கோ", "hi": "जिन्कगो"}, "pat": _c(r"gin?kgo", r"ஜின்கோ", r"जिन्कगो")},
    "ginger": {
        "label": {"en": "Ginger (inji, adrak)", "ta": "இஞ்சி", "hi": "अदरक"},
        "pat": _c(r"\bginger\b", r"\binji\b", r"adrak", r"sukku", r"இஞ்சி\S*", r"சுக்கு\S*", r"अदरक", r"सोंठ"),
    },
    "tulsi": {
        "label": {"en": "Holy basil (tulsi)", "ta": "துளசி", "hi": "तुलसी"},
        "pat": _c(r"tulsi", r"thulasi", r"holy basil", r"துளசி\S*", r"तुलसी"),
    },
    "ashwagandha": {
        "label": {"en": "Ashwagandha", "ta": "அமுக்கரா (அஸ்வகந்தா)", "hi": "अश्वगंधा"},
        "pat": _c(r"ashwagandha", r"amukkara", r"அமுக்கரா\S*", r"அஸ்வகந்தா", r"अश्वगंधा"),
    },
    "nilavembu": {
        "label": {"en": "Nilavembu kudineer", "ta": "நிலவேம்பு குடிநீர்", "hi": "नीलवेम्बु काढ़ा"},
        "pat": _c(r"nilavembu", r"kalmegh", r"நிலவேம்பு\S*", r"कालमेघ"),
    },
}

_SRC = {
    "liquorice": {"title": "Meta-analysis of glycyrrhizic acid and blood pressure (J Hum Hypertens, 2017)", "url": "https://pubmed.ncbi.nlm.nih.gov/28660884/"},
    "karela": {"title": "Randomised trial: bitter melon and metformin in type 2 diabetes", "url": "https://pubmed.ncbi.nlm.nih.gov/21211558/"},
    "fenugreek": {"title": "NCCIH: Fenugreek, usefulness and safety", "url": "https://www.nccih.nih.gov/health/fenugreek"},
    "fenugreek_blood": {"title": "Memorial Sloan Kettering: Fenugreek", "url": "https://www.mskcc.org/cancer-care/integrative-medicine/herbs/fenugreek"},
    "mayo": {"title": "Mayo Clinic: Herbal supplements and heart medicines may not mix", "url": "https://www.mayoclinic.org/health/herbal-supplements/MY01874"},
    "medsafe": {"title": "Medsafe safety alert: turmeric and warfarin (2018)", "url": "https://www.medsafe.govt.nz/safety/ews/2018/Turmeric.asp"},
    "ibuprofen": {"title": "Ibuprofen tablets prescribing information", "url": "https://www.drugs.com/pro/ibuprofen-tablets.html"},
    "simvastatin": {"title": "MHRA: simvastatin dose limit with amlodipine or diltiazem", "url": "https://www.gov.uk/drug-safety-update/simvastatin-dose-limitations-with-concomitant-amlodipine-or-diltiazem"},
    "record": {"title": "Allergy recorded in this patient's chart", "url": None},
    "chart": {"title": "Active medicines in this patient's chart", "url": None},
}

# (remedy, drug classes it clashes with, severity, evidence grade, source, message for the patient, message for the doctor)
REMEDY_RULES = [
    ("liquorice", {"antihypertensive"}, "avoid", "good", "liquorice", {
        "en": "Liquorice can push blood pressure up and work against your {drug}. Please avoid it until your doctor has replied.",
        "ta": "அதிமதுரம் இரத்த அழுத்தத்தை உயர்த்தி, உங்கள் {drug} மருந்துக்கு எதிராகச் செயல்படலாம். மருத்துவர் பதில் சொல்லும் வரை தவிர்க்கவும்.",
        "hi": "मुलेठी रक्तचाप बढ़ा सकती है और आपकी {drug} दवा के असर को कम कर सकती है। डॉक्टर के जवाब तक इसे न लें।",
    }, "Glycyrrhizic acid raised systolic BP by about 5 mmHg on average in pooled studies (at least 100 mg/day) and can lower potassium. Ask about dose and duration."),
    ("bitter_gourd", {"antidiabetic"}, "caution", "limited", "karela", {
        "en": "Concentrated bitter gourd juice may lower sugar further when taken with {drug}. Watch for shakiness or sweating, and tell your doctor. Eating it as a vegetable is a different matter.",
        "ta": "{drug} உடன் பாகற்காய் சாறு குடித்தால் சர்க்கரை மேலும் குறையலாம். நடுக்கம், வியர்வை இருந்தால் கவனிக்கவும்; மருத்துவரிடம் சொல்லவும். காய்கறியாகச் சாப்பிடுவது வேறு.",
        "hi": "{drug} के साथ करेले का गाढ़ा रस शुगर और घटा सकता है। कंपकंपी या पसीने पर ध्यान दें और डॉक्टर को बताएँ। सब्ज़ी के रूप में खाना अलग बात है।",
    }, "Modest glucose-lowering effect at 2 g/day in one randomised trial; direct interaction data are sparse. Consider closer glucose checks."),
    ("fenugreek", {"antidiabetic"}, "caution", "limited", "fenugreek", {
        "en": "Large amounts of fenugreek may lower sugar further when taken with {drug}. The amount used in cooking is not the concern. Tell your doctor.",
        "ta": "{drug} உடன் அதிக அளவு வெந்தயம் எடுத்தால் சர்க்கரை மேலும் குறையலாம். சமையலில் சேர்க்கும் அளவு பிரச்சினை இல்லை. மருத்துவரிடம் சொல்லவும்.",
        "hi": "{drug} के साथ ज़्यादा मात्रा में मेथी शुगर और घटा सकती है। खाना पकाने वाली मात्रा चिंता की बात नहीं है। डॉक्टर को बताएँ।",
    }, "NCCIH: large doses may cause a harmful drop in blood sugar. Study quality is low."),
    ("fenugreek", {"anticoagulant"}, "caution", "case_report", "fenugreek_blood", {
        "en": "Fenugreek in large amounts may add to bleeding risk with {drug}. Tell your doctor before continuing.",
        "ta": "{drug} உடன் அதிக வெந்தயம் இரத்தக்கசிவு அபாயத்தை அதிகரிக்கலாம். தொடரும் முன் மருத்துவரிடம் சொல்லவும்.",
        "hi": "{drug} के साथ ज़्यादा मेथी खून बहने का खतरा बढ़ा सकती है। आगे लेने से पहले डॉक्टर को बताएँ।",
    }, "Case reports of increased bleeding risk with warfarin. Consider an INR check."),
    ("garlic", {"anticoagulant", "antiplatelet"}, "caution", "limited", "mayo", {
        "en": "Garlic supplements or large raw amounts may raise bleeding risk with {drug}. Garlic used in cooking is not the concern. Tell your doctor.",
        "ta": "{drug} உடன் பூண்டு மாத்திரை அல்லது அதிக பச்சைப் பூண்டு இரத்தக்கசிவு அபாயத்தை உயர்த்தலாம். சமையலில் சேர்ப்பது பிரச்சினை இல்லை. மருத்துவரிடம் சொல்லவும்.",
        "hi": "{drug} के साथ लहसुन की गोलियाँ या ज़्यादा कच्चा लहसुन खून बहने का खतरा बढ़ा सकता है। पकाने में इस्तेमाल ठीक है। डॉक्टर को बताएँ।",
    }, "Additive bleeding risk; evidence is mostly case reports. Ask about supplements and planned procedures."),
    ("ginkgo", {"anticoagulant", "antiplatelet"}, "avoid", "limited", "mayo", {
        "en": "Ginkgo may raise bleeding risk with {drug}. Please avoid it until your doctor has replied.",
        "ta": "ஜின்கோ, {drug} உடன் இரத்தக்கசிவு அபாயத்தை உயர்த்தலாம். மருத்துவர் பதில் சொல்லும் வரை தவிர்க்கவும்.",
        "hi": "जिन्कगो {drug} के साथ खून बहने का खतरा बढ़ा सकता है। डॉक्टर के जवाब तक इसे न लें।",
    }, "Bleeding reported in combination with warfarin or aspirin, mostly in case reports."),
    ("turmeric", {"anticoagulant"}, "avoid", "case_report", "medsafe", {
        "en": "Turmeric or curcumin supplements can make {drug} act too strongly and cause bleeding. Please avoid supplements. Turmeric in food is fine.",
        "ta": "மஞ்சள் அல்லது குர்குமின் மாத்திரைகள் {drug} மருந்தின் விளைவை அதிகமாக்கி இரத்தக்கசிவை உண்டாக்கலாம். அவற்றைத் தவிர்க்கவும். உணவில் சேர்க்கும் மஞ்சள் பரவாயில்லை.",
        "hi": "हल्दी या करक्यूमिन की गोलियाँ {drug} का असर बहुत बढ़ाकर खून बहने का कारण बन सकती हैं। गोलियाँ न लें। खाने में हल्दी ठीक है।",
    }, "Medsafe case: INR rose above 10 within weeks of starting a turmeric product. Check the INR."),
]

_HYPERTENSION = re.compile(r"hypertensi|high blood pressure", re.IGNORECASE)


def classes_of(medicine: str) -> set[str]:
    name = medicine.lower()
    return {cls for cls, stems in DRUG_CLASSES.items() if any(s in name for s in stems)}


def find_remedies(raw: str) -> list[str]:
    text = clean(raw)
    return [key for key, spec in REMEDIES.items() if spec["pat"].search(text)]


def display_drug(name: str) -> str:
    return re.sub(r"\s*\(.*?\)", "", name).strip() or name


def _flag(kind, severity, evidence, source, subject, against, patient, doctor) -> dict:
    return {
        "kind": kind, "severity": severity, "evidence": evidence, "source": _SRC[source],
        "subject": subject, "against": against, "patient_message": patient, "doctor_message": doctor,
    }


def check_remedy(remedy_key: str | None, medicines: list[str], conditions: list[str]) -> list[dict]:
    """Flags for one home remedy against the patient's current medicines and recorded conditions."""
    if remedy_key is None:
        return []
    label = REMEDIES[remedy_key]["label"]["en"]
    flags = []
    for key, classes, severity, evidence, source, patient, doctor in REMEDY_RULES:
        if key != remedy_key:
            continue
        hits = [display_drug(m) for m in medicines if classes_of(m) & classes]
        if hits:
            drug = ", ".join(dict.fromkeys(hits))
            flags.append(_flag("remedy_drug", severity, evidence, source, label, drug, {k: v.format(drug=drug) for k, v in patient.items()}, doctor))
    if remedy_key == "liquorice" and not flags and any(_HYPERTENSION.search(c) for c in conditions):
        flags.append(_flag("remedy_condition", "avoid", "good", "liquorice", label, "Hypertension", {
            "en": "Liquorice can raise blood pressure, and high blood pressure is on your record. Please avoid it until your doctor has replied.",
            "ta": "அதிமதுரம் இரத்த அழுத்தத்தை உயர்த்தலாம்; உங்கள் பதிவில் உயர் இரத்த அழுத்தம் உள்ளது. மருத்துவர் பதில் சொல்லும் வரை தவிர்க்கவும்.",
            "hi": "मुलेठी रक्तचाप बढ़ा सकती है और आपके रिकॉर्ड में उच्च रक्तचाप दर्ज है। डॉक्टर के जवाब तक इसे न लें।",
        }, "Glycyrrhizic acid raised systolic BP by about 5 mmHg on average in pooled studies."))
    return flags


def _dose_mg(text: str) -> float | None:
    m = re.search(r"(\d+(?:\.\d+)?)\s*mg", text.lower())
    return float(m.group(1)) if m else None


def check_new_medicine(name: str, dosage: str, active: list[str], allergies: list[str], remedies: list[str]) -> list[dict]:
    """Flags a doctor should see before signing a new prescription line."""
    new = classes_of(name)
    shown = display_drug(name)
    flags: list[dict] = []

    for allergen in allergies:
        if allergen.strip().lower() in name.lower() or ("penicillin" in new and "penicillin" in classes_of(allergen)):
            flags.append(_flag("allergy", "stop", "recorded", "record", shown, allergen, None, f"{allergen} allergy is on record and {shown} belongs to the same group."))

    for other in active:
        theirs, theirs_shown = classes_of(other), display_drug(other)
        if new & theirs & {"paracetamol", "nsaid", "statin", "anticoagulant"} or theirs_shown.lower() == shown.lower():
            flags.append(_flag("duplicate", "caution", "recorded", "chart", shown, theirs_shown, None, f"{shown} overlaps with {theirs_shown}, which is already active. Check the total daily dose."))
        pairs = ((new, theirs), (theirs, new))
        if any("nsaid" in a and "anticoagulant" in b for a, b in pairs):
            flags.append(_flag("drug_drug", "avoid", "good", "ibuprofen", shown, theirs_shown, None, "Serious GI bleeding risk is higher with an NSAID plus a coumarin-type anticoagulant than with either alone."))
        if any("nsaid" in a and "ace_inhibitor" in b for a, b in pairs):
            flags.append(_flag("drug_drug", "caution", "good", "ibuprofen", shown, theirs_shown, None, "NSAIDs may reduce the blood pressure lowering effect of ACE inhibitors."))
        names = (name.lower(), other.lower())
        if any("simvastatin" in n for n in names) and any("amlodipine" in n for n in names):
            dose = _dose_mg(dosage) if "simvastatin" in names[0] else None
            severity = "avoid" if dose and dose > 20 else "caution"
            flags.append(_flag("drug_drug", severity, "good", "simvastatin", shown, theirs_shown, None, "Simvastatin should not exceed 20 mg a day together with amlodipine (myopathy and rhabdomyolysis risk)."))

    for key in remedies:
        for f in check_remedy(key, [name], []):
            f["doctor_message"] = f"The patient takes {REMEDIES[key]['label']['en']}. " + f["doctor_message"]
            flags.append(f)

    flags.sort(key=lambda f: -SEVERITY_RANK[f["severity"]])
    return flags


def worst(flags: list[dict]) -> str | None:
    return max((f["severity"] for f in flags), key=SEVERITY_RANK.__getitem__, default=None)
