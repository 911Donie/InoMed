"""Prescribing check: a new medicine against the patient's allergies and active medicines.

The list is short on purpose. Each rule carries its own source, and finding nothing means "not on our list", never "safe".
"""
import re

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

_SRC = {
    "ibuprofen": {"title": "Ibuprofen tablets prescribing information", "url": "https://www.drugs.com/pro/ibuprofen-tablets.html"},
    "simvastatin": {"title": "MHRA: simvastatin dose limit with amlodipine or diltiazem", "url": "https://www.gov.uk/drug-safety-update/simvastatin-dose-limitations-with-concomitant-amlodipine-or-diltiazem"},
    "record": {"title": "Allergy recorded in this patient's chart", "url": None},
    "chart": {"title": "Active medicines in this patient's chart", "url": None},
}


def classes_of(medicine: str) -> set[str]:
    name = medicine.lower()
    return {cls for cls, stems in DRUG_CLASSES.items() if any(s in name for s in stems)}


def display_drug(name: str) -> str:
    return re.sub(r"\s*\(.*?\)", "", name).strip() or name


def _flag(kind, severity, evidence, source, subject, against, doctor) -> dict:
    return {
        "kind": kind, "severity": severity, "evidence": evidence, "source": _SRC[source],
        "subject": subject, "against": against, "doctor_message": doctor,
    }


def _dose_mg(text: str) -> float | None:
    m = re.search(r"(\d+(?:\.\d+)?)\s*mg", text.lower())
    return float(m.group(1)) if m else None


def check_new_medicine(name: str, dosage: str, active: list[str], allergies: list[str]) -> list[dict]:
    """Flags a doctor should see before signing a new prescription line."""
    new = classes_of(name)
    shown = display_drug(name)
    flags: list[dict] = []

    for allergen in allergies:
        if allergen.strip().lower() in name.lower() or ("penicillin" in new and "penicillin" in classes_of(allergen)):
            flags.append(_flag("allergy", "stop", "recorded", "record", shown, allergen, f"{allergen} allergy is on record and {shown} belongs to the same group."))

    for other in active:
        theirs, theirs_shown = classes_of(other), display_drug(other)
        if new & theirs & {"paracetamol", "nsaid", "statin", "anticoagulant"} or theirs_shown.lower() == shown.lower():
            flags.append(_flag("duplicate", "caution", "recorded", "chart", shown, theirs_shown, f"{shown} overlaps with {theirs_shown}, which is already active. Check the total daily dose."))
        pairs = ((new, theirs), (theirs, new))
        if any("nsaid" in a and "anticoagulant" in b for a, b in pairs):
            flags.append(_flag("drug_drug", "avoid", "good", "ibuprofen", shown, theirs_shown, "Serious GI bleeding risk is higher with an NSAID plus a coumarin-type anticoagulant than with either alone."))
        if any("nsaid" in a and "ace_inhibitor" in b for a, b in pairs):
            flags.append(_flag("drug_drug", "caution", "good", "ibuprofen", shown, theirs_shown, "NSAIDs may reduce the blood pressure lowering effect of ACE inhibitors."))
        names = (name.lower(), other.lower())
        if any("simvastatin" in n for n in names) and any("amlodipine" in n for n in names):
            dose = _dose_mg(dosage) if "simvastatin" in names[0] else None
            severity = "avoid" if dose and dose > 20 else "caution"
            flags.append(_flag("drug_drug", severity, "good", "simvastatin", shown, theirs_shown, "Simvastatin should not exceed 20 mg a day together with amlodipine (myopathy and rhabdomyolysis risk)."))

    flags.sort(key=lambda f: -SEVERITY_RANK[f["severity"]])
    return flags


def worst(flags: list[dict]) -> str | None:
    return max((f["severity"] for f in flags), key=SEVERITY_RANK.__getitem__, default=None)
