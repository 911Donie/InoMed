"""Synthetic demo data for the Care Loop: a small panel of patients and aggregated district counts.

Everything here is invented and marked is_demo. Patients are added once; district counts are rebuilt whenever the
day changes so the radar always shows a live-looking window.
"""
from datetime import date, datetime, timedelta, timezone
import random

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.care.rehearsal import Routine
from app.models.ai_engine import PatientAIChoice
from app.models.care_loop import CommunityDailyCount, PatientRoutine, RemedyLog, TeachBackSession
from app.models.clinical import Allergy, Diagnosis, Medication, Prescription, PrescriptionItem, VitalMeasurement
from app.models.enums import ConsentStatus, PrescriptionStatus, RelationshipStatus, UserRole
from app.models.features import MedicationDoseLog, SymptomLog
from app.models.organization import Doctor, Patient
from app.models.relationship import ConsentRecord, DoctorPatientRelationship
from app.models.user import User
from app.security.crypto import hash_password

# Usual weekly counts for (fever, stomach, respiratory), all invented
DISTRICTS = {
    "Chennai": (60, 42, 88), "Tiruvallur": (30, 21, 40), "Vellore": (24, 18, 33), "Salem": (28, 22, 36), "Dharmapuri": (12, 10, 15),
    "Nilgiris": (3, 2, 9), "Coimbatore": (36, 24, 52), "Erode": (20, 15, 27), "Tiruchirappalli": (26, 20, 34), "Cuddalore": (18, 16, 22),
    "Dindigul": (15, 13, 20), "Thanjavur": (19, 17, 24), "Madurai": (33, 26, 44), "Ramanathapuram": (9, 8, 11), "Tirunelveli": (22, 18, 29),
    "Kanniyakumari": (14, 11, 23),
}
# (district, syndrome index, multiplier over the last 7 days)
RISES = [("Coimbatore", 0, 2.7), ("Erode", 0, 2.1), ("Madurai", 1, 2.2)]
SYNDROME_ORDER = ("fever", "stomach", "respiratory")


def _seed_counts(db: Session, today: date) -> None:
    newest = db.query(func.max(CommunityDailyCount.day)).filter(CommunityDailyCount.is_demo.is_(True)).scalar()
    if newest == today:
        return
    db.query(CommunityDailyCount).filter(CommunityDailyCount.is_demo.is_(True)).delete()
    db.flush()
    taken = {(d, s) for d, s in db.query(CommunityDailyCount.district, CommunityDailyCount.syndrome)}
    rises = {(d, i): m for d, i, m in RISES}
    for district, weekly in DISTRICTS.items():
        for i, syndrome in enumerate(SYNDROME_ORDER):
            if (district, syndrome) in taken:
                continue
            rng = random.Random(f"{district}:{syndrome}")
            for back in range(35):
                level = weekly[i] / 7 * (rises.get((district, i), 1) if back < 7 else 1)
                count = max(0, round(rng.gauss(level, level * 0.16)))
                db.add(CommunityDailyCount(day=today - timedelta(days=back), district=district, syndrome=syndrome, count=count, is_demo=True))


def _done(first: str | None = None, *, again: bool = True) -> dict:
    """A settled topic: right at once, or wrong first and then right (again) or still wrong."""
    if first is None:
        return {"status": "understood", "attempts": 1, "first_said": None, "via": "voice"}
    return {"status": "retaught" if again else "needs_help", "attempts": 2, "first_said": first, "via": "question"}


PANEL = [
    {
        "email": "lakshmi.demo", "name": "DEMO Lakshmi Perumal", "mrn": "003", "born": date(1968, 3, 4), "sex": "female", "blood": "A+", "lang": "ta", "district": "Coimbatore",
        "diagnosis": ("E11", "Type 2 Diabetes (DEMO)"),
        "medicine": {"medication_name": "Glimepiride (DEMO)", "dosage": "2 mg", "frequency": "Once daily", "food_timing": "before_food", "timing_slots": ["morning"], "purpose": "Lowers blood sugar.", "side_effects": "Low sugar: shakiness, sweating, dizziness.", "precautions": "Do not skip meals."},
        "started": 24, "taken_days": [0, 1, 3],
        "said": "காலையில் சாப்பிட்ட பிறகு ஒரு மாத்திரை, சரியானதும் நிறுத்திடுவேன்",
        "results": {"purpose": _done(), "timing": _done(), "food": _done("after_food"), "duration": _done(), "missed_dose": _done(), "stopping": _done("stop", again=False)},
        "score": (67, 83, True),
        "remedy": ("பாகற்காய் சாறு", "bitter_gourd", "Every morning, one glass"),
        "bp": (128, 82), "symptom": ("தலைச்சுற்றல்", 5, "attention", 1),
    },
    {
        "email": "joseph.demo", "name": "DEMO Joseph Antony", "mrn": "004", "born": date(1959, 8, 21), "sex": "male", "blood": "B+", "lang": "en", "district": "Tiruchirappalli",
        "diagnosis": ("I48", "Atrial Fibrillation (DEMO)"),
        "medicine": {"medication_name": "Warfarin (DEMO)", "dosage": "3 mg", "frequency": "Once daily", "food_timing": "any", "timing_slots": ["evening"], "purpose": "Prevents blood clots.", "side_effects": "Unusual bleeding or bruising.", "precautions": "Keep INR appointments. Ask before any new medicine or supplement."},
        "started": 60, "taken_days": list(range(14)),
        "said": "One tablet every evening. If I miss one I take it the next day, never two.",
        "results": {"purpose": _done(), "timing": _done(), "duration": _done(), "missed_dose": _done(), "stopping": _done()},
        "score": (100, 100, False),
        "remedy": ("Turmeric curcumin capsules", "turmeric", "Two capsules a day for knee pain"),
        "bp": (132, 80), "symptom": None,
    },
    {
        "email": "farida.demo", "name": "DEMO Farida Begum", "mrn": "005", "born": date(1991, 1, 17), "sex": "female", "blood": "O+", "lang": "hi", "district": "Erode",
        "diagnosis": ("D50", "Iron Deficiency Anaemia (DEMO)"),
        "medicine": {"medication_name": "Ferrous Ascorbate (DEMO)", "dosage": "100 mg", "frequency": "Once daily", "food_timing": "after_food", "timing_slots": ["night"], "purpose": "Restores iron.", "side_effects": "Dark stools, constipation, nausea.", "precautions": "Do not take together with tea or milk."},
        "started": 20, "taken_days": [5, 6, 7, 8, 9],
        "said": None, "results": None, "score": None, "remedy": None,
        "bp": (108, 70), "symptom": None,
    },
    {
        "email": "ravi.demo", "name": "DEMO Ravi Shankar", "mrn": "006", "born": date(1974, 6, 9), "sex": "male", "blood": "AB+", "lang": "en", "district": "Coimbatore",
        "diagnosis": ("I10", "Essential Hypertension (DEMO)"),
        "medicine": {"medication_name": "Telmisartan (DEMO)", "dosage": "40 mg", "frequency": "Once daily", "food_timing": "any", "timing_slots": ["morning"], "purpose": "Lowers blood pressure.", "side_effects": "Dizziness in the first days.", "precautions": "Avoid potassium supplements unless prescribed."},
        "started": 75, "taken_days": list(range(14)),
        "said": "Every morning for three months, I ask you before stopping.",
        "results": {"purpose": _done(), "timing": _done(), "duration": _done(), "missed_dose": _done("double"), "stopping": _done()},
        "score": (80, 100, True),
        "remedy": None, "bp": (126, 80), "symptom": None,
    },
]


# One ordinary day per demo patient. Monday is 0.
DAYS = {
    # Canteen cook: leaves before dawn, bag stays in a locker
    "patient.demo": {"wake": "04:15", "sleep": "21:30", "breakfast": "10:30", "lunch": "14:30", "dinner": "19:30", "away_from": "04:40", "away_to": "14:00", "away_days": [0, 1, 2, 3, 4, 5], "can_take_away": False, "tea": ["04:30", "16:30"]},
    # Tailor who skips breakfast and fasts on Fridays
    "lakshmi.demo": {"wake": "05:30", "sleep": "22:00", "lunch": "12:30", "dinner": "20:30", "tea": ["06:00", "16:00"], "fast_days": [4]},
    "joseph.demo": {"wake": "06:00", "sleep": "21:30", "breakfast": "08:00", "lunch": "13:00", "dinner": "20:00", "tea": ["06:30", "16:00"]},
    # Tea right after dinner, and Ramadan falls inside a long course
    "farida.demo": {"wake": "06:00", "sleep": "23:00", "breakfast": "08:30", "lunch": "13:30", "dinner": "20:30", "tea": ["07:30", "17:00", "21:00"], "fasts_ramadan": True},
    "ravi.demo": {"wake": "06:30", "sleep": "22:30", "breakfast": "08:15", "lunch": "13:15", "dinner": "20:15", "away_from": "09:00", "away_to": "18:30", "away_days": [0, 1, 2, 3, 4], "tea": ["08:15", "16:30"]},
}


def _seed_days(db: Session) -> None:
    """Adds what is missing and never changes what a person has saved. The invented demo patients agree to AI use."""
    for name, day in DAYS.items():
        patient = db.query(Patient).join(User, Patient.user_id == User.id).filter(User.email == f"{name}@unifiedcare.example", Patient.is_demo.is_(True)).first()
        if patient is None:
            continue
        if db.get(PatientRoutine, patient.id) is None:
            db.add(PatientRoutine(patient_id=patient.id, day=Routine(**day).model_dump(), is_demo=True))
        if db.get(PatientAIChoice, patient.id) is None:
            db.add(PatientAIChoice(patient_id=patient.id, allowed=True))


def seed_care_loop_data(db: Session) -> None:
    """Safe to run on every start-up."""
    now = datetime.now(timezone.utc)
    today = now.date()
    _seed_counts(db, today)

    doctor = db.query(Doctor).join(User, Doctor.user_id == User.id).filter(User.email == "doctor.verified@unifiedcare.example").first()
    if not doctor:
        _seed_days(db)
        db.commit()
        return

    password = None
    for p in PANEL:
        email = f"{p['email']}@unifiedcare.example"
        if db.query(User.id).filter(User.email == email).first():
            continue
        password = password or hash_password("DemoPass#2026")
        user = User(email=email, full_name=p["name"], password_hash=password, role=UserRole.PATIENT.value, preferred_language=p["lang"], is_demo=True)
        db.add(user)
        db.flush()
        patient = Patient(
            user_id=user.id, medical_record_number=f"DEMO-UC-PAT-{p['mrn']}", date_of_birth=p["born"], biological_sex=p["sex"],
            blood_group=p["blood"], district=p["district"], is_demo=True,
        )
        db.add(patient)
        db.flush()

        started = now - timedelta(days=p["started"])
        code, condition = p["diagnosis"]
        rx = Prescription(
            patient_id=patient.id, creator_doctor_id=doctor.id, status=PrescriptionStatus.ACTIVE.value, diagnosis_reference=condition,
            digital_signature_status="clinician_signed", is_demo=True, created_at=started,
        )
        db.add_all([
            DoctorPatientRelationship(
                doctor_id=doctor.id, patient_id=patient.id, hospital_id=doctor.hospital_id, relationship_type="primary_care",
                status=RelationshipStatus.ACTIVE.value, can_view_records=True, can_create_records=True,
            ),
            ConsentRecord(patient_id=patient.id, granted_to_doctor_id=doctor.id, scope="full_ehr_read_and_care", purpose="Ongoing care (DEMO)", status=ConsentStatus.GRANTED.value),
            Diagnosis(patient_id=patient.id, doctor_id=doctor.id, icd10_code=code, condition_name=condition, severity="moderate", clinical_status="active", diagnosed_date=started.date(), is_demo=True),
            VitalMeasurement(patient_id=patient.id, systolic_bp=p["bp"][0], diastolic_bp=p["bp"][1], heart_rate_bpm=76, source="clinic_visit", measured_at=now - timedelta(days=6), is_demo=True),
            rx,
        ])
        db.flush()
        med = p["medicine"]
        item = PrescriptionItem(prescription_id=rx.id, duration_days=90, **med)
        db.add_all([
            item,
            Medication(
                patient_id=patient.id, prescription_id=rx.id, prescribed_by_doctor_id=doctor.id, medication_name=med["medication_name"],
                dosage=med["dosage"], frequency=med["frequency"], start_date=started.date(), is_current=True, is_demo=True,
            ),
        ])
        db.flush()

        for back in p["taken_days"]:
            for slot in med["timing_slots"]:
                db.add(MedicationDoseLog(patient_id=patient.id, prescription_item_id=item.id, dose_date=today - timedelta(days=back), slot=slot, status="taken"))
        if p["results"]:
            first, final, attention = p["score"]
            db.add(TeachBackSession(
                patient_id=patient.id, prescription_item_id=item.id, status="completed", said_text=p["said"], results=p["results"],
                first_try_percent=first, final_percent=final, needs_attention=attention, is_demo=True,
                created_at=now - timedelta(days=2), completed_at=now - timedelta(days=2),
            ))
        if p["remedy"]:
            name, key, how = p["remedy"]
            db.add(RemedyLog(patient_id=patient.id, name=name, remedy_key=key, how_taken=how, is_demo=True, created_at=now - timedelta(days=2)))
        if p["symptom"]:
            text, severity, level, back = p["symptom"]
            db.add(SymptomLog(
                patient_id=patient.id, symptom=text, severity=severity, triage_level=level, triage_reasons=[f"Severity rated {severity}/10 (5 or above)."],
                doctors_notified=1, status="open", is_demo=True, created_at=now - timedelta(days=back),
            ))
        if p["mrn"] == "004":
            db.add(Allergy(patient_id=patient.id, recorded_by_doctor_id=doctor.id, allergen="Ibuprofen", reaction="Stomach bleeding", severity="severe", recorded_at=date(2023, 5, 2), is_demo=True))
    _seed_days(db)
    db.commit()
