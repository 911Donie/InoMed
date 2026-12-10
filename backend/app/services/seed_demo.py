from datetime import date, datetime, timedelta, timezone
import uuid

from sqlalchemy.orm import Session

from app.models.audit import AuditLog
from app.models.care_and_ai import EducationArticle, HealthReminder, Message, Notification, PreventiveCarePlan
from app.models.clinical import (
    Allergy,
    Appointment,
    Consultation,
    Diagnosis,
    LaboratoryResult,
    MedicalRecord,
    MedicalRecordVersion,
    Medication,
    Prescription,
    PrescriptionItem,
    Vaccination,
    VitalMeasurement,
)
from app.models.enums import (
    ConsentStatus,
    PrescriptionStatus,
    PreventiveItemStatus,
    RecordStatus,
    RelationshipStatus,
    UserRole,
    VerificationStatus,
)
from app.models.organization import (
    Department,
    Doctor,
    DoctorVerificationRequest,
    Hospital,
    HospitalAdmission,
    Patient,
)
from app.models.relationship import ConsentRecord, DoctorPatientRelationship
from app.models.user import User
from app.security.crypto import compute_record_signature, hash_password


def seed_demo_data(db: Session) -> None:
    """Seeds synthetic demonstration accounts and longitudinal demo clinical records idempotently."""
    existing = db.query(User).filter(User.email == "patient.demo@unifiedcare.example").first()
    if existing:
        return

    demo_pw = hash_password("DemoPass#2026")
    now = datetime.now(timezone.utc)

    # 1. Users
    admin_user = User(
        email="admin.demo@unifiedcare.example",
        full_name="DEMO System Administrator",
        phone_number="+91-44-0000-0001",
        password_hash=demo_pw,
        role=UserRole.ADMIN.value,
        is_demo=True,
    )
    hosp_admin_user = User(
        email="hospital.demo@unifiedcare.example",
        full_name="DEMO Dr. Meenakshi (Hospital Admin)",
        phone_number="+91-422-0000-0002",
        password_hash=demo_pw,
        role=UserRole.HOSPITAL_ADMIN.value,
        is_demo=True,
    )
    doc_verified_user = User(
        email="doctor.verified@unifiedcare.example",
        full_name="DEMO Dr. Karthik Subramanian",
        phone_number="+91-422-0000-0003",
        password_hash=demo_pw,
        role=UserRole.DOCTOR.value,
        is_demo=True,
    )
    doc_colleague_user = User(
        email="doctor.colleague@unifiedcare.example",
        full_name="DEMO Dr. Priya Natarajan",
        phone_number="+91-422-0000-0004",
        password_hash=demo_pw,
        role=UserRole.DOCTOR.value,
        is_demo=True,
    )
    doc_unverified_user = User(
        email="doctor.unverified@unifiedcare.example",
        full_name="DEMO Dr. Arjun Ramesh (Pending)",
        phone_number="+91-422-0000-0005",
        password_hash=demo_pw,
        role=UserRole.DOCTOR.value,
        is_demo=True,
    )
    patient1_user = User(
        email="patient.demo@unifiedcare.example",
        full_name="DEMO Ananya Sundaram",
        phone_number="+91-98400-00001",
        password_hash=demo_pw,
        role=UserRole.PATIENT.value,
        preferred_language="en",
        is_demo=True,
    )
    patient2_user = User(
        email="patient2.demo@unifiedcare.example",
        full_name="DEMO Senthil Kumar",
        phone_number="+91-98400-00002",
        password_hash=demo_pw,
        role=UserRole.PATIENT.value,
        preferred_language="ta",
        is_demo=True,
    )

    db.add_all([
        admin_user,
        hosp_admin_user,
        doc_verified_user,
        doc_colleague_user,
        doc_unverified_user,
        patient1_user,
        patient2_user,
    ])
    db.flush()

    # 2. Hospital & Departments
    hospital = Hospital(
        admin_user_id=hosp_admin_user.id,
        name="DEMO Coimbatore Community & Rural Care Hospital",
        registration_number="DEMO-TN-HOSP-2026",
        hospital_type="community_multi_specialty",
        address="42 Avinashi Road, Peelamedu",
        city="Coimbatore",
        state="Tamil Nadu",
        phone="+91-422-0000-1000",
        email="contact@demo-hospital.unifiedcare.example",
        verification_status=VerificationStatus.APPROVED.value,
        is_rural_clinic=True,
        is_demo=True,
    )
    db.add(hospital)
    db.flush()

    dept_med = Department(
        hospital_id=hospital.id,
        name="General & Preventive Medicine",
        description="Primary care, chronic disease follow-up, and rural teleconsultation.",
        head_doctor_name="DEMO Dr. Karthik Subramanian",
    )
    dept_cardio = Department(
        hospital_id=hospital.id,
        name="Cardiology & Metabolic Care",
        description="Hypertension and lipid screening clinic.",
        head_doctor_name="DEMO Dr. Priya Natarajan",
    )
    db.add_all([dept_med, dept_cardio])
    db.flush()

    # 3. Doctors
    doc_verified = Doctor(
        user_id=doc_verified_user.id,
        hospital_id=hospital.id,
        department_id=dept_med.id,
        medical_license_number="DEMO-TNMC-88421",
        licensing_authority="Tamil Nadu Medical Council (DEMO)",
        specialisation="Internal & Preventive Medicine",
        qualifications="MBBS, MD (General Medicine)",
        years_of_experience=11,
        verification_status=VerificationStatus.APPROVED.value,
        availability_schedule={
            "monday": ["09:00-13:00", "16:00-18:00"],
            "wednesday": ["09:00-13:00"],
            "friday": ["10:00-14:00"],
        },
        teleconsultation_enabled=True,
        is_demo=True,
    )
    doc_colleague = Doctor(
        user_id=doc_colleague_user.id,
        hospital_id=hospital.id,
        department_id=dept_cardio.id,
        medical_license_number="DEMO-TNMC-91204",
        licensing_authority="Tamil Nadu Medical Council (DEMO)",
        specialisation="Cardiology",
        qualifications="MBBS, DM (Cardiology)",
        years_of_experience=9,
        verification_status=VerificationStatus.APPROVED.value,
        availability_schedule={"tuesday": ["10:00-15:00"], "thursday": ["10:00-15:00"]},
        teleconsultation_enabled=True,
        is_demo=True,
    )
    doc_unverified = Doctor(
        user_id=doc_unverified_user.id,
        hospital_id=hospital.id,
        department_id=dept_med.id,
        medical_license_number="DEMO-TNMC-PENDING-09",
        licensing_authority="Tamil Nadu Medical Council (DEMO)",
        specialisation="Family Medicine",
        qualifications="MBBS",
        years_of_experience=3,
        verification_status=VerificationStatus.PENDING.value,
        teleconsultation_enabled=False,
        is_demo=True,
    )
    db.add_all([doc_verified, doc_colleague, doc_unverified])
    db.flush()

    db.add(
        DoctorVerificationRequest(
            doctor_id=doc_unverified.id,
            submitted_license_number=doc_unverified.medical_license_number,
            submitted_authority=doc_unverified.licensing_authority,
            supporting_notes="DEMO pending verification request for admin review queue.",
            status=VerificationStatus.PENDING.value,
        )
    )

    # 4. Patients
    patient1 = Patient(
        user_id=patient1_user.id,
        medical_record_number="DEMO-UC-PAT-001",
        date_of_birth=date(1979, 5, 14),
        biological_sex="female",
        blood_group="O+",
        address="18 Bharathi Park Cross Road, Saibaba Colony",
        district="Coimbatore",
        emergency_contact_name="DEMO Sundaram R.",
        emergency_contact_phone="+91-98400-00099",
        emergency_contact_relation="Spouse",
        family_history_notes="Maternal history of Type 2 Diabetes and hypertension (DEMO).",
        lifestyle_factors={"activity": "light_walking_2_days_week", "tobacco_use": "no", "diet": "south_indian_home_cooked"},
        is_demo=True,
    )
    patient2 = Patient(
        user_id=patient2_user.id,
        medical_record_number="DEMO-UC-PAT-002",
        date_of_birth=date(1988, 11, 2),
        biological_sex="male",
        blood_group="B+",
        district="Erode",
        emergency_contact_name="DEMO Kavitha S.",
        emergency_contact_phone="+91-98400-00088",
        emergency_contact_relation="Sister",
        is_demo=True,
    )
    db.add_all([patient1, patient2])
    db.flush()

    # 5. Care Relationships & Consent (Patient 1 <-> Verified Doctor & Hospital; Patient 2 has NO relationship with doc_verified)
    db.add_all([
        DoctorPatientRelationship(
            doctor_id=doc_verified.id,
            patient_id=patient1.id,
            hospital_id=hospital.id,
            relationship_type="primary_care",
            status=RelationshipStatus.ACTIVE.value,
            can_view_records=True,
            can_create_records=True,
        ),
        ConsentRecord(
            patient_id=patient1.id,
            granted_to_doctor_id=doc_verified.id,
            scope="full_ehr_read_and_care",
            purpose="Ongoing primary preventive care and chronic follow-up (DEMO)",
            status=ConsentStatus.GRANTED.value,
        ),
        ConsentRecord(
            patient_id=patient1.id,
            granted_to_hospital_id=hospital.id,
            scope="hospital_care_coordination",
            purpose="Outpatient and laboratory report coordination (DEMO)",
            status=ConsentStatus.GRANTED.value,
        ),
    ])

    # 6. Clinical History for Patient 1
    db.add_all([
        Allergy(
            patient_id=patient1.id,
            recorded_by_doctor_id=doc_verified.id,
            allergen="Penicillin",
            reaction="Skin rash and urticaria",
            severity="moderate",
            recorded_at=date(2024, 3, 12),
            is_demo=True,
        ),
        Diagnosis(
            patient_id=patient1.id,
            doctor_id=doc_verified.id,
            icd10_code="I10",
            condition_name="Essential Hypertension (Stage 1 - DEMO)",
            severity="moderate",
            clinical_status="active",
            diagnosed_date=date(2025, 8, 18),
            notes="Managed with lifestyle modification and low-dose antihypertensive.",
            is_demo=True,
        ),
        Diagnosis(
            patient_id=patient1.id,
            doctor_id=doc_verified.id,
            icd10_code="R73.01",
            condition_name="Impaired Fasting Glucose (DEMO)",
            severity="mild",
            clinical_status="active",
            diagnosed_date=date(2026, 2, 10),
            notes="Advised dietary carbohydrate moderation and 3-month HbA1c review.",
            is_demo=True,
        ),
    ])

    # Longitudinal Vitals (4 timestamps for Recharts & Risk Trends)
    vitals_data = [
        (now - timedelta(days=180), 124, 80, 74, 96.0, 188.0, 64.0, 160.0, 25.0, 99.0, 36.7),
        (now - timedelta(days=120), 130, 84, 76, 104.0, 196.0, 65.2, 160.0, 25.5, 98.0, 36.6),
        (now - timedelta(days=60), 136, 88, 78, 112.0, 208.0, 66.0, 160.0, 25.8, 98.0, 36.8),
        (now - timedelta(days=7), 142, 90, 80, 118.0, 214.0, 66.8, 160.0, 26.1, 98.0, 36.7),
    ]
    for dt, sbp, dbp, hr, glu, chol, wt, ht, bmi, spo2, temp in vitals_data:
        db.add(
            VitalMeasurement(
                patient_id=patient1.id,
                recorded_by_user_id=doc_verified_user.id,
                systolic_bp=sbp,
                diastolic_bp=dbp,
                heart_rate_bpm=hr,
                blood_glucose_mg_dl=glu,
                total_cholesterol_mg_dl=chol,
                weight_kg=wt,
                height_cm=ht,
                bmi=bmi,
                spo2_percent=spo2,
                temperature_c=temp,
                source="clinic_visit",
                measured_at=dt,
                is_demo=True,
            )
        )

    # Lab Results
    db.add_all([
        LaboratoryResult(
            patient_id=patient1.id,
            ordered_by_doctor_id=doc_verified.id,
            test_name="HbA1c (Glycated Haemoglobin)",
            test_category="Endocrinology",
            result_value=6.3,
            result_text="6.3",
            unit="%",
            reference_range_low=4.0,
            reference_range_high=5.6,
            reference_range_text="4.0 - 5.6 % (Normal)",
            is_abnormal=True,
            lab_name="DEMO Coimbatore Diagnostics Lab",
            collected_at=now - timedelta(days=10),
            is_demo=True,
        ),
        LaboratoryResult(
            patient_id=patient1.id,
            ordered_by_doctor_id=doc_verified.id,
            test_name="LDL Cholesterol",
            test_category="Lipid Panel",
            result_value=138.0,
            result_text="138",
            unit="mg/dL",
            reference_range_low=0.0,
            reference_range_high=100.0,
            reference_range_text="< 100 mg/dL (Optimal)",
            is_abnormal=True,
            lab_name="DEMO Coimbatore Diagnostics Lab",
            collected_at=now - timedelta(days=10),
            is_demo=True,
        ),
        LaboratoryResult(
            patient_id=patient1.id,
            ordered_by_doctor_id=doc_verified.id,
            test_name="Haemoglobin",
            test_category="Haematology",
            result_value=12.8,
            result_text="12.8",
            unit="g/dL",
            reference_range_low=12.0,
            reference_range_high=15.5,
            reference_range_text="12.0 - 15.5 g/dL",
            is_abnormal=False,
            lab_name="DEMO Coimbatore Diagnostics Lab",
            collected_at=now - timedelta(days=10),
            is_demo=True,
        ),
    ])

    # Vaccinations
    db.add_all([
        Vaccination(
            patient_id=patient1.id,
            vaccine_name="Tdap (Tetanus, Diphtheria, Pertussis)",
            dose_number=1,
            administered_date=date(2022, 6, 15),
            next_due_date=date(2032, 6, 15),
            administered_by="DEMO Primary Health Centre",
            is_demo=True,
        ),
        Vaccination(
            patient_id=patient1.id,
            vaccine_name="Seasonal Influenza Vaccine",
            dose_number=1,
            administered_date=date(2025, 10, 10),
            next_due_date=date.today() + timedelta(days=20),
            administered_by="DEMO Coimbatore Community Hospital",
            is_demo=True,
        ),
    ])

    # Consultation & Medical Record with Version History
    consult = Consultation(
        patient_id=patient1.id,
        doctor_id=doc_verified.id,
        hospital_id=hospital.id,
        chief_complaint="Routine blood pressure & fasting glucose follow-up (DEMO)",
        clinical_notes="Patient reports occasional morning headache. Adherent to evening walk 2 days/week. Advised daily 30-min brisk walk and salt restriction.",
        assessment="Borderline elevated BP (142/90 mmHg) and impaired fasting glucose (118 mg/dL).",
        treatment_plan="Continue Amlodipine 5mg OD, repeat lipid & HbA1c in 12 weeks.",
        follow_up_date=date.today() + timedelta(days=21),
        consultation_date=now - timedelta(days=7),
        is_demo=True,
    )
    db.add(consult)
    db.flush()

    rec_sig = compute_record_signature({"title": "Cardiometabolic Follow-up Assessment (DEMO)", "version": 1})
    rec = MedicalRecord(
        patient_id=patient1.id,
        creator_doctor_id=doc_verified.id,
        hospital_id=hospital.id,
        consultation_id=consult.id,
        record_type="clinical_note",
        title="Cardiometabolic Follow-up Assessment (DEMO)",
        summary="Follow-up note documenting blood pressure trend and lifestyle guidance.",
        clinical_content={
            "bp_reading": "142/90 mmHg",
            "fasting_glucose": "118 mg/dL",
            "plan": "Lifestyle modification and antihypertensive therapy.",
        },
        version_number=1,
        status=RecordStatus.FINALISED.value,
        signature_hash=rec_sig,
        is_demo=True,
    )
    db.add(rec)
    db.flush()
    db.add(
        MedicalRecordVersion(
            medical_record_id=rec.id,
            version_number=1,
            editor_doctor_id=doc_verified.id,
            title=rec.title,
            summary=rec.summary,
            clinical_content=rec.clinical_content,
            amendment_reason="Initial finalised clinical note",
            signature_hash=rec_sig,
        )
    )

    # Prescription (active v1)
    rx_sig = compute_record_signature({"patient": str(patient1.id), "med": "Amlodipine 5mg", "v": 1})
    rx = Prescription(
        patient_id=patient1.id,
        creator_doctor_id=doc_verified.id,
        consultation_id=consult.id,
        version_number=1,
        status=PrescriptionStatus.ACTIVE.value,
        diagnosis_reference="Essential Hypertension (DEMO)",
        instructions="Take after breakfast with water. Monitor blood pressure twice weekly.",
        valid_until=date.today() + timedelta(days=90),
        signature_hash=rx_sig,
        is_demo=True,
    )
    db.add(rx)
    db.flush()
    db.add(
        PrescriptionItem(
            prescription_id=rx.id,
            medication_name="Amlodipine (DEMO)",
            dosage="5 mg",
            frequency="Once daily (Morning)",
            duration_days=90,
            route="oral",
            special_instructions="Do not skip doses; avoid sudden posture changes.",
        )
    )
    db.add(
        Medication(
            patient_id=patient1.id,
            prescription_id=rx.id,
            prescribed_by_doctor_id=doc_verified.id,
            medication_name="Amlodipine (DEMO)",
            dosage="5 mg",
            frequency="Once daily",
            start_date=date.today() - timedelta(days=7),
            is_current=True,
            is_demo=True,
        )
    )

    # Appointments
    db.add(
        Appointment(
            patient_id=patient1.id,
            doctor_id=doc_verified.id,
            hospital_id=hospital.id,
            scheduled_start=now + timedelta(days=5, hours=2),
            scheduled_end=now + timedelta(days=5, hours=2, minutes=30),
            appointment_type="teleconsultation",
            reason="Follow-up blood pressure and home log review (DEMO)",
            status="scheduled",
            is_follow_up=True,
            # Meet link left pending so the doctor "attach Google Meet link" flow can be demonstrated
            teleconsultation_link=None,
            is_demo=True,
        )
    )

    # Preventive Care Plans & Reminders
    db.add_all([
        PreventiveCarePlan(
            patient_id=patient1.id,
            doctor_id=doc_verified.id,
            title_en="Quarterly HbA1c & Fasting Lipid Screening",
            title_ta="காலாண்டு HbA1c மற்றும் கொழுப்பு பரிசோதனை",
            category="preventive_screening",
            description_en="Repeat HbA1c and lipid panel in 12 weeks to track lifestyle progress.",
            description_ta="வாழ்க்கை முறை மாற்றங்களின் முன்னேற்றத்தை கண்காணிக்க 12 வாரங்களில் HbA1c பரிசோதனை செய்யவும்.",
            recommended_frequency="Every 3 months",
            due_date=date.today() + timedelta(days=60),
            status=PreventiveItemStatus.APPROVED.value,
            clinician_notes="Approved during DEMO consultation.",
            is_demo=True,
        ),
        PreventiveCarePlan(
            patient_id=patient1.id,
            doctor_id=doc_verified.id,
            title_en="DASH Low-Sodium Diet & 30-Min Daily Walk",
            title_ta="குறைந்த உப்பு உணவு மற்றும் தினசரி 30 நிமிட நடைப்பயிற்சி",
            category="lifestyle",
            description_en="Reduce added salt (<5g/day), include greens and pulses, and walk briskly 5 days a week.",
            description_ta="தினசரி உப்பை குறைத்து, கீரை மற்றும் பருப்பு வகைகளை சேர்க்கவும்; வாரம் 5 நாட்கள் நடைப்பயிற்சி செய்யவும்.",
            recommended_frequency="Daily",
            status=PreventiveItemStatus.APPROVED.value,
            is_demo=True,
        ),
        HealthReminder(
            patient_id=patient1.id,
            reminder_type="medication",
            title="Morning Amlodipine 5 mg (DEMO)",
            instructions="Take 1 tablet after breakfast.",
            scheduled_for=now + timedelta(hours=12),
            recurrence="daily",
            is_demo=True,
        ),
        HealthReminder(
            patient_id=patient1.id,
            reminder_type="vaccination",
            title="Annual Influenza Booster Due (DEMO)",
            instructions="Schedule seasonal flu vaccine at community clinic.",
            scheduled_for=now + timedelta(days=20),
            recurrence="annual",
            is_demo=True,
        ),
        HealthReminder(
            patient_id=patient1.id,
            reminder_type="diagnostic_test",
            title="Fasting Blood Glucose & Lipid Panel (DEMO)",
            instructions="Fast for 8-10 hours prior to morning sample collection.",
            scheduled_for=now + timedelta(days=14),
            recurrence="once",
            is_demo=True,
        ),
    ])

    # Messaging & Notifications
    db.add(
        Message(
            sender_user_id=doc_verified_user.id,
            recipient_user_id=patient1_user.id,
            patient_id=patient1.id,
            subject="Follow-up Home BP Log Reminder (DEMO)",
            body="Hello Ananya, please record your morning blood pressure readings twice this week before our teleconsultation.",
            is_demo=True,
        )
    )
    db.add(
        Notification(
            user_id=patient1_user.id,
            category="appointment",
            title="Upcoming appointment reminder",
            message_preview="You have an upcoming teleconsultation scheduled in your UnifiedCare calendar.",
            action_url="/patient/appointments",
        )
    )

    # Bilingual Education Articles (for Preventive Dashboard & AI Assistant RAG)
    articles = [
        EducationArticle(
            slug="understanding-blood-pressure",
            category="hypertension",
            title_en="Understanding Blood Pressure Readings (Systolic & Diastolic)",
            title_ta="இரத்த அழுத்த அளவீடுகளைப் புரிந்துகொள்ளுதல்",
            summary_en="Learn what the top and bottom blood pressure numbers mean and why routine checks matter.",
            summary_ta="இரத்த அழுத்தத்தின் மேல் மற்றும் கீழ் எண்களின் அர்த்தத்தை எளிமையாகப் புரிந்துகொள்ளுங்கள்.",
            content_en=(
                "Blood pressure is measured in millimetres of mercury (mmHg) as two numbers: systolic (pressure when the heart beats) "
                "over diastolic (pressure when the heart rests). A normal reading is generally below 120/80 mmHg. "
                "Consistently elevated readings above 130/80 or 140/90 mmHg should be reviewed by a doctor, as high blood pressure often has no early symptoms. "
                "Healthy steps include reducing salt intake, eating potassium-rich vegetables, regular brisk walking, stress management, and taking prescribed medicines consistently."
            ),
            content_ta=(
                "இரத்த அழுத்தம் mmHg அளவில் இரண்டு எண்களாகக் கணக்கிடப்படுகிறது: சிஸ்டாலிக் (இதயம் துடிக்கும்போது உள்ள அழுத்தம்) மற்றும் டயாஸ்டாலிக் (இதயம் ஓய்வெடுக்கும்போது உள்ள அழுத்தம்). "
                "பொதுவாக சாதாரண அளவு 120/80 mmHg-க்குக் கீழ் இருக்கும். 130/80 அல்லது 140/90 mmHg-க்கு மேல் தொடர்ந்து இருந்தால் மருத்துவரிடம் ஆலோசிக்க வேண்டும். "
                "குறைந்த உப்பு உணவு, காய்கறிகள், தினசரி நடைப்பயிற்சி மற்றும் மருத்துவர் பரிந்துரைத்த மருந்துகளை தவறாமல் உட்கொள்வது இரத்த அழுத்தத்தைக் கட்டுப்படுத்த உதவும்."
            ),
            source_citation="WHO Hypertension Care & ICMR Guidelines",
        ),
        EducationArticle(
            slug="hba1c-and-blood-glucose-guide",
            category="diabetes_awareness",
            title_en="What HbA1c and Fasting Blood Glucose Mean",
            title_ta="HbA1c மற்றும் சர்க்கரை அளவு பரிசோதனை விளக்கம்",
            summary_en="Simple guide to understanding fasting glucose and 3-month average HbA1c lab reports.",
            summary_ta="வெறும் வயிற்று சர்க்கரை அளவு மற்றும் 3 மாத சராசரி HbA1c அறிக்கையைப் புரிந்துகொள்ளுதல்.",
            content_en=(
                "Fasting blood glucose measures sugar levels after 8 hours without food (standard reference 70-99 mg/dL). "
                "HbA1c reflects your average blood sugar over the past 2 to 3 months. Below 5.7% is typical; 5.7%-6.4% is considered an elevated/prediabetes range, "
                "and 6.5% or above requires clinical evaluation. Balanced fibre-rich meals, regular physical activity, and doctor follow-ups help prevent complications."
            ),
            content_ta=(
                "வெறும் வயிற்று சர்க்கரை பரிசோதனை 8 மணி நேரம் உணவின்றி இருக்கும்போது அளவிடப்படுகிறது (சாதாரண அளவு 70-99 mg/dL). "
                "HbA1c என்பது கடந்த 2-3 மாதங்களின் சராசரி இரத்த சர்க்கரை அளவைக் காட்டுகிறது. 5.7% முதல் 6.4% வரை உயர்ந்த நிலையாகக் கருதப்படுகிறது. "
                "நார்ச்சத்து நிறைந்த உணவு, உடற்பயிற்சி மற்றும் மருத்துவப் பின்தொடர்தல் சர்க்கரை அளவைக் கட்டுப்படுத்த உதவுகிறது."
            ),
            source_citation="ADA Standards of Care & ICMR Diabetes Guidelines",
        ),
        EducationArticle(
            slug="cholesterol-and-heart-prevention",
            category="cardiovascular",
            title_en="Cholesterol, Lipid Profiles & Heart Health",
            title_ta="கொழுப்பு பரிசோதனை மற்றும் இதய ஆரோக்கியம்",
            summary_en="How LDL, HDL, and total cholesterol affect long-term cardiovascular wellness.",
            summary_ta="LDL, HDL மற்றும் மொத்த கொழுப்பு இதய ஆரோக்கியத்தை எவ்வாறு பாதிக்கின்றன.",
            content_en=(
                "A lipid profile checks Total Cholesterol (desirable <200 mg/dL), LDL ('bad' cholesterol, optimal <100 mg/dL), "
                "HDL ('good' cholesterol), and triglycerides. Replacing deep-fried and trans-fat foods with whole grains, nuts, pulses, and regular exercise supports healthy lipid levels."
            ),
            content_ta=(
                "லிப்பிட் பரிசோதனை மொத்த கொழுப்பு (<200 mg/dL), LDL மற்றும் HDL அளவுகளைச் சரிபார்க்கிறது. "
                "வறுத்த உணவுகளைக் குறைத்து, முழு தானியங்கள், பருப்பு வகைகள் மற்றும் உடற்பயிற்சியை மேற்கொள்வது இதய ஆரோக்கியத்திற்கு நல்லது."
            ),
            source_citation="WHO Cardiovascular Prevention Guidance",
        ),
        EducationArticle(
            slug="rural-teleconsultation-and-adherence",
            category="preventive_care",
            title_en="Preparing for Your Teleconsultation & Medication Adherence",
            title_ta="தொலைமருத்துவ ஆலோசனை மற்றும் மருந்து ஒழுங்கு",
            summary_en="How to prepare questions, track symptoms, and avoid missing essential medications.",
            summary_ta="மருத்துவர் ஆலோசனைக்குத் தயாராகுதல் மற்றும் மருந்துகளை தவறாமல் எடுத்துக்கொள்ளும் முறைகள்.",
            content_en=(
                "Before a consultation, list your current medicines, allergies, and recent blood pressure or sugar readings. "
                "Never stop prescribed blood pressure or diabetes medicine suddenly without speaking to your doctor, even if you feel well."
            ),
            content_ta=(
                "மருத்துவர் ஆலோசனைக்கு முன் உங்கள் தற்போதைய மருந்துகள், ஒவ்வாமை மற்றும் சமீபத்திய அளவீடுகளைக் குறித்துக் கொள்ளுங்கள். "
                "நலமாக உணர்ந்தாலும் மருத்துவரின் ஆலோசனையின்றி மருந்துகளை நிறுத்த வேண்டாம்."
            ),
            source_citation="National Telemedicine & Preventive Care Handbook",
        ),
    ]
    db.add_all(articles)

    db.add(
        AuditLog(
            actor_user_id=doc_verified_user.id,
            actor_role=UserRole.DOCTOR.value,
            patient_id=patient1.id,
            event_type="demo_seed",
            resource_type="patient_ehr",
            resource_id=str(patient1.id),
            action="seed_synthetic_demo_record",
            outcome="success",
            metadata_json={"note": "Synthetic demonstration dataset initialized"},
        )
    )

    db.commit()

