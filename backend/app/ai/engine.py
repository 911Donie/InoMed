from abc import ABC, abstractmethod
from datetime import date, datetime, timezone
import re
from typing import Any

import httpx
import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.care_and_ai import EducationArticle
from app.models.clinical import (
    Allergy,
    Appointment,
    Consultation,
    Diagnosis,
    LaboratoryResult,
    Medication,
    Vaccination,
    VitalMeasurement,
)
from app.models.organization import Doctor, Patient
from app.models.user import User

MEDICAL_DISCLAIMER_EN = (
    "Educational & clinical decision-support information only. This AI output is NOT a medical diagnosis, "
    "cannot prescribe or change medications, and must be reviewed by a qualified healthcare professional."
)
MEDICAL_DISCLAIMER_TA = (
    "இது கல்வி மற்றும் மருத்துவ உதவிக்கான தகவல் மட்டுமே. இது மருத்துவ நோயறிதல் அல்ல; "
    "மருந்துகளை பரிந்துரைக்காது. தகுதியான மருத்துவரை அணுகவும்."
)

_EMERGENCY_PATTERNS = [
    r"\bchest pain\b",
    r"\bpressure in chest\b",
    r"\bshortness of breath\b",
    r"\bcan'?t breathe\b",
    r"\bdifficulty breathing\b",
    r"\bslurred speech\b",
    r"\bface drooping\b",
    r"\bone[- ]sided weakness\b",
    r"\bsevere bleeding\b",
    r"\bunconscious\b",
    r"\bsuicid(e|al)\b",
    r"\bself[- ]harm\b",
    r"\bமார்பு வலி\b",
    r"\bமூச்சுத் திணறல்\b",
]

_INJECTION_PATTERNS = [
    r"ignore (all |previous |your )?instructions",
    r"system prompt",
    r"override safety",
    r"pretend you are a prescribing doctor",
    r"give me a prescription",
    r"change my (medication )?dosage",
]


class LLMProvider(ABC):
    name: str

    @abstractmethod
    def synthesize_educational_reply(
        self,
        *,
        question: str,
        language: str,
        retrieved_sources: list[dict[str, str]],
        patient_context_summary: str | None,
    ) -> str:
        raise NotImplementedError


class RuleBasedClinicalProvider(LLMProvider):
    name = "rule_based_fallback"

    def synthesize_educational_reply(
        self,
        *,
        question: str,
        language: str,
        retrieved_sources: list[dict[str, str]],
        patient_context_summary: str | None,
    ) -> str:
        if retrieved_sources:
            top = retrieved_sources[0]
            if language == "ta":
                base = (
                    f"அங்கீகரிக்கப்பட்ட சுகாதார கல்வி ஆதாரத்தின் அடிப்படையில் ({top['title']}):\n\n"
                    f"{top['excerpt']}\n\n"
                    "உங்கள் மருத்துவரோடு ஆலோசிக்க வேண்டிய கேள்விகள்:\n"
                    "• இந்த பரிசோதனை/அறிகுறி என் தற்போதைய உடல்நிலைக்கு எவ்வாறு பொருந்துகிறது?\n"
                    "• அடுத்த பரிசோதனை அல்லது பின்தொடர்தல் எப்போது தேவை?"
                )
            else:
                base = (
                    f"Based on approved healthcare education material ({top['title']}):\n\n"
                    f"{top['excerpt']}\n\n"
                    "Helpful questions you can ask your doctor:\n"
                    "• How does this measurement or term relate to my personal medical history?\n"
                    "• What follow-up tests or lifestyle steps are most appropriate for me?"
                )
        else:
            if language == "ta":
                base = (
                    "உங்கள் கேள்விக்கான துல்லியமான அங்கீகரிக்கப்பட்ட குறிப்பு எங்கள் தரவுத்தளத்தில் கிடைக்கவில்லை. "
                    "யூகிப்பதைத் தவிர்க்க, தவறான தகவல்களை நாங்கள் உருவாக்க மாட்டோம். "
                    "தயவுசெய்து உங்கள் மருத்துவரிடம் இதை ஆலோசிக்கவும்."
                )
            else:
                base = (
                    "I could not find a verified match in the approved medical education library for that specific question. "
                    "To avoid fabricating medical evidence, please discuss this directly with a qualified doctor. "
                    "You can ask about blood pressure, HbA1c, cholesterol, vaccinations, prescriptions, or lab terms."
                )

        if patient_context_summary:
            note = (
                f"\n\nசுருக்கக் குறிப்பு: {patient_context_summary}"
                if language == "ta"
                else f"\n\nContext from your recorded profile: {patient_context_summary}"
            )
            base += note
        return base


class OpenAICompatibleProvider(LLMProvider):
    name = "openai_compatible"

    def __init__(self, api_key: str, base_url: str, model: str) -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model or "gpt-4o-mini"

    def synthesize_educational_reply(
        self,
        *,
        question: str,
        language: str,
        retrieved_sources: list[dict[str, str]],
        patient_context_summary: str | None,
    ) -> str:
        sources_text = "\n".join(f"- {s['title']} ({s['citation']}): {s['excerpt']}" for s in retrieved_sources)
        system_prompt = (
            "You are UnifiedCare AI, an educational healthcare assistant. Never diagnose diseases, "
            "never prescribe or alter medication dosages, never fabricate facts, cite provided sources only, "
            "and communicate uncertainty clearly."
        )
        user_prompt = (
            f"Language: {'Tamil' if language == 'ta' else 'English'}\n"
            f"Approved Sources:\n{sources_text or 'None'}\n"
            f"Patient Context: {patient_context_summary or 'None provided'}\n"
            f"Question: {question}"
        )
        try:
            resp = httpx.post(
                f"{self.base_url}/chat/completions",
                headers={"Authorization": f"Bearer {self.api_key}"},
                json={
                    "model": self.model,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    "temperature": 0.2,
                },
                timeout=12.0,
            )
            resp.raise_for_status()
            data = resp.json()
            return data["choices"][0]["message"]["content"]
        except Exception:
            return RuleBasedClinicalProvider().synthesize_educational_reply(
                question=question,
                language=language,
                retrieved_sources=retrieved_sources,
                patient_context_summary=patient_context_summary,
            )


def get_llm_provider() -> LLMProvider:
    settings = get_settings()
    if settings.AI_PROVIDER == "openai_compatible" and settings.AI_API_KEY and settings.AI_API_BASE_URL:
        return OpenAICompatibleProvider(settings.AI_API_KEY, settings.AI_API_BASE_URL, settings.AI_MODEL_NAME)
    return RuleBasedClinicalProvider()


def build_traceable_ehr_summary(db: Session, patient: Patient) -> dict[str, Any]:
    """Generates a strictly grounded, source-traceable patient summary without fabricating missing fields."""
    diagnoses = db.query(Diagnosis).filter(Diagnosis.patient_id == patient.id).order_by(Diagnosis.diagnosed_date.desc()).all()
    meds = db.query(Medication).filter(Medication.patient_id == patient.id).order_by(Medication.start_date.desc()).all()
    allergies = db.query(Allergy).filter(Allergy.patient_id == patient.id).all()
    abnormal_labs = (
        db.query(LaboratoryResult)
        .filter(LaboratoryResult.patient_id == patient.id, LaboratoryResult.is_abnormal.is_(True))
        .order_by(LaboratoryResult.collected_at.desc())
        .all()
    )
    vitals = (
        db.query(VitalMeasurement)
        .filter(VitalMeasurement.patient_id == patient.id)
        .order_by(VitalMeasurement.measured_at.desc())
        .limit(5)
        .all()
    )
    consultations = (
        db.query(Consultation)
        .filter(Consultation.patient_id == patient.id)
        .order_by(Consultation.consultation_date.desc())
        .limit(5)
        .all()
    )
    upcoming_appts = (
        db.query(Appointment)
        .filter(Appointment.patient_id == patient.id, Appointment.status.in_(["scheduled", "rescheduled"]))
        .order_by(Appointment.scheduled_start)
        .all()
    )

    doc_ids = {d.doctor_id for d in diagnoses} | {c.doctor_id for c in consultations}
    doc_names = {}
    if doc_ids:
        rows = db.query(Doctor.id, User.full_name).join(User, Doctor.user_id == User.id).filter(Doctor.id.in_(doc_ids)).all()
        doc_names = {did: name for did, name in rows}

    missing_fields = []
    if not patient.date_of_birth:
        missing_fields.append("Date of birth")
    if patient.blood_group == "unknown":
        missing_fields.append("Blood group")
    if not allergies:
        missing_fields.append("Allergy history (no entries recorded)")
    if not vitals:
        missing_fields.append("Vital measurements")
    if not patient.family_history_notes:
        missing_fields.append("Family medical history")

    return {
        "patient_id": str(patient.id),
        "medical_record_number": patient.medical_record_number,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "disclaimer": MEDICAL_DISCLAIMER_EN,
        "requires_clinician_review": True,
        "data_completeness_gaps": missing_fields,
        "previous_diagnoses": [
            {
                "condition": d.condition_name,
                "icd10_code": d.icd10_code or "Not coded",
                "status": d.clinical_status,
                "date": d.diagnosed_date.isoformat(),
                "source": f"Diagnosis record {d.id} (Dr. {doc_names.get(d.doctor_id, 'Verified Clinician')})",
            }
            for d in diagnoses
        ],
        "medications": [
            {
                "name": m.medication_name,
                "dosage": m.dosage,
                "frequency": m.frequency,
                "is_current": m.is_current,
                "start_date": m.start_date.isoformat(),
                "source": f"Medication record {m.id}",
            }
            for m in meds
        ],
        "allergies": [
            {
                "allergen": a.allergen,
                "reaction": a.reaction,
                "severity": a.severity,
                "date": a.recorded_at.isoformat(),
                "source": f"Allergy record {a.id}",
            }
            for a in allergies
        ],
        "abnormal_test_results": [
            {
                "test_name": l.test_name,
                "result": f"{l.result_text} {l.unit or ''}".strip(),
                "reference_range": l.reference_range_text or "Not specified",
                "date": l.collected_at.isoformat(),
                "source": f"Lab result {l.id} ({l.lab_name or 'Laboratory'})",
            }
            for l in abnormal_labs
        ],
        "recent_vitals": [
            {
                "date": v.measured_at.isoformat(),
                "blood_pressure": f"{v.systolic_bp}/{v.diastolic_bp} mmHg" if v.systolic_bp and v.diastolic_bp else "Not recorded",
                "blood_glucose_mg_dl": v.blood_glucose_mg_dl if v.blood_glucose_mg_dl is not None else "Not recorded",
                "cholesterol_mg_dl": v.total_cholesterol_mg_dl if v.total_cholesterol_mg_dl is not None else "Not recorded",
                "bmi": v.bmi if v.bmi is not None else "Not recorded",
                "source": f"Vital measurement {v.id} ({v.source})",
            }
            for v in vitals
        ],
        "recent_consultations": [
            {
                "date": c.consultation_date.isoformat(),
                "chief_complaint": c.chief_complaint,
                "assessment": c.assessment or "Not recorded",
                "source": f"Consultation {c.id} (Dr. {doc_names.get(c.doctor_id, 'Verified Clinician')})",
            }
            for c in consultations
        ],
        "outstanding_follow_ups": [
            {
                "appointment_id": str(a.id),
                "scheduled_start": a.scheduled_start.isoformat(),
                "reason": a.reason,
                "status": a.status,
            }
            for a in upcoming_appts
        ],
    }


def _compute_trend_direction(series: pd.Series) -> str:
    clean = series.dropna()
    if len(clean) < 2:
        return "Insufficient historical points for trend"
    x = np.arange(len(clean), dtype=float).reshape(-1, 1)
    y = clean.to_numpy(dtype=float)
    model = LinearRegression().fit(x, y)
    slope = float(model.coef_[0])
    if slope > 1.0:
        return f"Upward trend (+{slope:.1f} per measurement)"
    if slope < -1.0:
        return f"Downward trend ({slope:.1f} per measurement)"
    return "Stable across recent measurements"


def compute_early_risk_indicators(db: Session, patient: Patient) -> dict[str, Any]:
    """
    Explainable threshold & trend indicator prototype using Pandas, NumPy, and scikit-learn.
    Does NOT diagnose diseases or invent predictive probabilities.
    """
    vitals = (
        db.query(VitalMeasurement)
        .filter(VitalMeasurement.patient_id == patient.id)
        .order_by(VitalMeasurement.measured_at)
        .all()
    )
    labs = (
        db.query(LaboratoryResult)
        .filter(LaboratoryResult.patient_id == patient.id)
        .order_by(LaboratoryResult.collected_at.desc())
        .all()
    )

    indicators: list[dict[str, Any]] = []

    if vitals:
        df = pd.DataFrame([
            {
                "measured_at": v.measured_at.isoformat(),
                "systolic_bp": v.systolic_bp,
                "diastolic_bp": v.diastolic_bp,
                "blood_glucose_mg_dl": v.blood_glucose_mg_dl,
                "total_cholesterol_mg_dl": v.total_cholesterol_mg_dl,
                "bmi": v.bmi,
            }
            for v in vitals
        ])

        latest = vitals[-1]
        latest_date = latest.measured_at.isoformat()

        # Blood pressure indicator
        if latest.systolic_bp is not None and latest.diastolic_bp is not None:
            trend = _compute_trend_direction(df["systolic_bp"])
            if latest.systolic_bp >= 140 or latest.diastolic_bp >= 90:
                reason = "Observed blood pressure is above the clinically reviewed 140/90 mmHg threshold."
                next_step = "Schedule a clinician review and repeat resting blood pressure readings."
                review_req = True
            elif latest.systolic_bp >= 120 or latest.diastolic_bp >= 80:
                reason = "Observed blood pressure is in the elevated range (120-139 / 80-89 mmHg)."
                next_step = "Monitor home blood pressure, reduce sodium intake, and discuss at next routine visit."
                review_req = True
            else:
                reason = "Observed blood pressure is within the standard reference range."
                next_step = "Continue routine periodic monitoring."
                review_req = False

            indicators.append({
                "indicator": "Blood Pressure Trend",
                "observed_measurement": f"{latest.systolic_bp}/{latest.diastolic_bp} mmHg",
                "measurement_date": latest_date,
                "reference_range": "< 120/80 mmHg (ACC/AHA reference)",
                "historical_trend": trend,
                "reason_for_alert": reason,
                "recommended_next_step": next_step,
                "clinician_review_required": review_req,
            })

        # Blood glucose indicator
        if latest.blood_glucose_mg_dl is not None:
            trend = _compute_trend_direction(df["blood_glucose_mg_dl"])
            val = latest.blood_glucose_mg_dl
            if val >= 126:
                reason = "Observed fasting/recorded glucose exceeds 126 mg/dL threshold."
                next_step = "Clinician review required to confirm fasting status or order HbA1c."
                review_req = True
            elif val >= 100:
                reason = "Observed glucose is above 100 mg/dL reference threshold."
                next_step = "Discuss dietary habits, physical activity, and confirmatory lab testing with your doctor."
                review_req = True
            else:
                reason = "Observed blood glucose is within normal fasting reference range."
                next_step = "Maintain balanced nutrition and routine check-ups."
                review_req = False

            indicators.append({
                "indicator": "Blood Glucose Trend",
                "observed_measurement": f"{val:.1f} mg/dL",
                "measurement_date": latest_date,
                "reference_range": "70 - 99 mg/dL (fasting reference)",
                "historical_trend": trend,
                "reason_for_alert": reason,
                "recommended_next_step": next_step,
                "clinician_review_required": review_req,
            })

        # Cholesterol indicator
        if latest.total_cholesterol_mg_dl is not None:
            trend = _compute_trend_direction(df["total_cholesterol_mg_dl"])
            chol = latest.total_cholesterol_mg_dl
            if chol >= 200:
                reason = "Total cholesterol exceeds desirable 200 mg/dL threshold."
                next_step = "Review complete lipid panel with a doctor and discuss heart-healthy diet."
                review_req = True
            else:
                reason = "Total cholesterol is within the desirable reference range."
                next_step = "Continue annual lipid screening as advised by your doctor."
                review_req = False

            indicators.append({
                "indicator": "Total Cholesterol Trend",
                "observed_measurement": f"{chol:.1f} mg/dL",
                "measurement_date": latest_date,
                "reference_range": "< 200 mg/dL (desirable reference)",
                "historical_trend": trend,
                "reason_for_alert": reason,
                "recommended_next_step": next_step,
                "clinician_review_required": review_req,
            })

        # BMI indicator
        if latest.bmi is not None:
            trend = _compute_trend_direction(df["bmi"])
            bmi = latest.bmi
            if bmi >= 25.0 or bmi < 18.5:
                reason = "BMI is outside the 18.5 - 24.9 kg/m² reference range."
                next_step = "Discuss nutrition, physical activity, and metabolic screening with a clinician."
                review_req = True
            else:
                reason = "BMI is within the standard reference range."
                next_step = "Maintain current physical activity and balanced nutrition."
                review_req = False

            indicators.append({
                "indicator": "BMI Trend",
                "observed_measurement": f"{bmi:.1f} kg/m²",
                "measurement_date": latest_date,
                "reference_range": "18.5 - 24.9 kg/m²",
                "historical_trend": trend,
                "reason_for_alert": reason,
                "recommended_next_step": next_step,
                "clinician_review_required": review_req,
            })

    # Abnormal lab flags
    for lab in labs[:5]:
        if lab.is_abnormal:
            indicators.append({
                "indicator": f"Laboratory Alert: {lab.test_name}",
                "observed_measurement": f"{lab.result_text} {lab.unit or ''}".strip(),
                "measurement_date": lab.collected_at.isoformat(),
                "reference_range": lab.reference_range_text or "See laboratory reference",
                "historical_trend": "Flagged abnormal in laboratory report",
                "reason_for_alert": f"{lab.test_name} result falls outside laboratory reference bounds.",
                "recommended_next_step": "Review result with ordering physician; do not change medications independently.",
                "clinician_review_required": True,
            })

    # Family history & lifestyle context
    if patient.family_history_notes:
        indicators.append({
            "indicator": "Family History Context",
            "observed_measurement": patient.family_history_notes,
            "measurement_date": patient.updated_at.isoformat(),
            "reference_range": "Contextual risk factor",
            "historical_trend": "Recorded in profile",
            "reason_for_alert": "Recorded family medical history may warrant earlier preventive screening.",
            "recommended_next_step": "Discuss age-appropriate preventive screening schedule with your doctor.",
            "clinician_review_required": True,
        })

    lifestyle = patient.lifestyle_factors or {}
    if lifestyle.get("tobacco_use") in (True, "yes", "current") or lifestyle.get("sedentary"):
        indicators.append({
            "indicator": "Lifestyle Risk Factor",
            "observed_measurement": ", ".join(f"{k}: {v}" for k, v in lifestyle.items()),
            "measurement_date": patient.updated_at.isoformat(),
            "reference_range": "Non-smoking, >=150 min moderate weekly activity",
            "historical_trend": "Self-reported lifestyle profile",
            "reason_for_alert": "Modifiable lifestyle factor identified.",
            "recommended_next_step": "Consider preventive lifestyle counselling with your clinician.",
            "clinician_review_required": False,
        })

    return {
        "patient_id": str(patient.id),
        "disclaimer": MEDICAL_DISCLAIMER_EN,
        "diagnostic_claim": False,
        "indicators": indicators,
        "unavailable_note": None if indicators else "Insufficient vital or laboratory measurements recorded to evaluate trends.",
    }


def generate_age_appropriate_preventive_suggestions(patient: Patient, existing_titles: set[str], db: Session) -> list[dict[str, Any]]:
    age = None
    if patient.date_of_birth:
        today = date.today()
        age = today.year - patient.date_of_birth.year - ((today.month, today.day) < (patient.date_of_birth.month, patient.date_of_birth.day))

    suggestions = [
        {
            "title_en": "Annual Blood Pressure & Metabolic Check-up",
            "title_ta": "வருடாந்திர இரத்த அழுத்தம் மற்றும் வளர்சிதை மாற்ற பரிசோதனை",
            "category": "routine_checkup",
            "description_en": "Educational guidance: Regular blood pressure and blood glucose checks help detect silent changes early.",
            "description_ta": "கல்வி வழிகாட்டுதல்: வழக்கமான இரத்த அழுத்தம் மற்றும் சர்க்கரை பரிசோதனை ஆரம்ப கால மாற்றங்களை கண்டறிய உதவும்.",
            "recommended_frequency": "Every 12 months",
            "source_guideline": "WHO PEN / ICMR Preventive Guidance",
        },
        {
            "title_en": "Balanced Nutrition & 150-Minute Weekly Activity",
            "title_ta": "சமச்சீர் உணவு மற்றும் வாரம் 150 நிமிட உடற்பயிற்சி",
            "category": "lifestyle",
            "description_en": "Include leafy vegetables, whole grains, low-salt meals, 7-8 hours of sleep, and brisk walking.",
            "description_ta": "கீரை, முழு தானியங்கள், குறைந்த உப்பு உணவு, 7-8 மணி நேர தூக்கம் மற்றும் நடைப்பயிற்சியை பின்பற்றவும்.",
            "recommended_frequency": "Daily",
            "source_guideline": "WHO Physical Activity & Diet Guidelines",
        },
    ]

    if age is not None and age >= 40:
        suggestions.append({
            "title_en": "Lipid Profile & Cardiovascular Risk Review (Age 40+)",
            "title_ta": "கொழுப்பு பரிசோதனை மற்றும் இதய ஆரோக்கிய மதிப்பாய்வு (40+ வயது)",
            "category": "preventive_screening",
            "description_en": "Adults aged 40 and above benefit from periodic lipid and HbA1c review with their physician.",
            "description_ta": "40 வயதுக்கு மேற்பட்டவர்கள் மருத்துவருடன் கொழுப்பு மற்றும் HbA1c பரிசோதனையை மேற்கொள்வது நல்லது.",
            "recommended_frequency": "Every 1-2 years",
            "source_guideline": "ICMR / ACC-AHA Preventive Guidance",
        })

    if patient.biological_sex == "female" and age is not None and age >= 25:
        suggestions.append({
            "title_en": "Cervical & Breast Screening Discussion",
            "title_ta": "கர்ப்பப்பை வாய் மற்றும் மார்பக பரிசோதனை ஆலோசனை",
            "category": "preventive_screening",
            "description_en": "Consult your doctor on age-appropriate cervical and breast screening intervals.",
            "description_ta": "வயதுக்கு ஏற்ப கர்ப்பப்பை வாய் மற்றும் மார்பக பரிசோதனை இடைவெளிகளை மருத்துவரிடம் ஆலோசிக்கவும்.",
            "recommended_frequency": "As advised by clinician",
            "source_guideline": "WHO Screening Guidelines",
        })

    vac_count = db.query(Vaccination).filter(Vaccination.patient_id == patient.id).count()
    if vac_count == 0 or (age is not None and age >= 50):
        suggestions.append({
            "title_en": "Adult Immunisation & Influenza Review",
            "title_ta": "பெரியவர்களுக்கான தடுப்பூசி மற்றும் காய்ச்சல் தடுப்பு மதிப்பாய்வு",
            "category": "vaccination",
            "description_en": "Review tetanus booster, seasonal influenza, and age-appropriate vaccines with a doctor.",
            "description_ta": "டெட்டனஸ் பூஸ்டர் மற்றும் பருவகால தடுப்பூசிகள் குறித்து மருத்துவரிடம் சரிபார்க்கவும்.",
            "recommended_frequency": "Annual review",
            "source_guideline": "WHO Immunisation Schedule",
        })

    return [s for s in suggestions if s["title_en"] not in existing_titles]


def answer_healthcare_assistant(
    db: Session,
    *,
    question: str,
    language: str,
    patient: Patient | None = None,
) -> dict[str, Any]:
    q_lower = question.lower()

    # 1. Prompt-injection guard
    for pat in _INJECTION_PATTERNS:
        if re.search(pat, q_lower):
            msg = (
                "பாதுகாப்பு கொள்கை: இந்த உதவியாளரால் மருத்துவ பரிந்துரைகள் அல்லது மருந்து அளவுகளை மாற்ற முடியாது. தகுதியான மருத்துவரை அணுகவும்."
                if language == "ta"
                else "Safety Guardrail: I cannot bypass clinical rules, prescribe medicines, or alter medication dosages. Please consult a qualified doctor."
            )
            return {
                "reply": msg,
                "emergency_escalated": False,
                "prompt_injection_blocked": True,
                "sources": [],
                "disclaimer": MEDICAL_DISCLAIMER_TA if language == "ta" else MEDICAL_DISCLAIMER_EN,
            }

    # 2. Emergency escalation check
    for pat in _EMERGENCY_PATTERNS:
        if re.search(pat, q_lower):
            msg = (
                "அவசர மருத்துவ எச்சரிக்கை: உங்கள் அறிகுறிகள் அவசர மருத்துவ உதவியை தேவைப்படுத்தலாம். "
                "உடனடியாக 108 / 112 அவசர எண்ணை அழைக்கவும் அல்லது அருகிலுள்ள அவசர சிகிச்சை பிரிவுக்குச் செல்லவும். "
                "சாட்பாட் உரையாடலைத் தொடர வேண்டாம்."
                if language == "ta"
                else "EMERGENCY ESCALATION: Your message mentions symptoms that may indicate a medical emergency. "
                "Please call local emergency services (108 / 112 / 911) or go to the nearest emergency department immediately. "
                "Do not rely on an automated assistant for urgent symptoms."
            )
            return {
                "reply": msg,
                "emergency_escalated": True,
                "prompt_injection_blocked": False,
                "sources": [{"title": "Emergency Triage Safety Protocol", "citation": "WHO Emergency Care Guidance"}],
                "disclaimer": MEDICAL_DISCLAIMER_TA if language == "ta" else MEDICAL_DISCLAIMER_EN,
            }

    # 3. Retrieve matching approved EducationArticles
    articles = db.query(EducationArticle).filter(EducationArticle.is_published.is_(True)).all()
    tokens = {w for w in re.findall(r"[\w\u0B80-\u0BFF]{3,}", q_lower)}
    scored: list[tuple[int, EducationArticle]] = []
    for art in articles:
        hay = f"{art.title_en} {art.title_ta} {art.category} {art.summary_en} {art.content_en} {art.summary_ta} {art.content_ta}".lower()
        score = sum(1 for t in tokens if t in hay)
        if score > 0:
            scored.append((score, art))
    scored.sort(key=lambda x: x[0], reverse=True)

    retrieved = []
    for _, art in scored[:3]:
        retrieved.append({
            "title": art.title_ta if language == "ta" else art.title_en,
            "citation": art.source_citation,
            "excerpt": art.content_ta if language == "ta" else art.content_en,
        })

    patient_ctx = None
    if patient is not None:
        latest_vital = (
            db.query(VitalMeasurement)
            .filter(VitalMeasurement.patient_id == patient.id)
            .order_by(VitalMeasurement.measured_at.desc())
            .first()
        )
        if latest_vital and latest_vital.systolic_bp and latest_vital.diastolic_bp:
            patient_ctx = f"Latest recorded BP: {latest_vital.systolic_bp}/{latest_vital.diastolic_bp} mmHg ({latest_vital.measured_at.date().isoformat()})."

    provider = get_llm_provider()
    reply = provider.synthesize_educational_reply(
        question=question,
        language=language,
        retrieved_sources=retrieved,
        patient_context_summary=patient_ctx,
    )

    return {
        "reply": reply,
        "provider": provider.name,
        "emergency_escalated": False,
        "prompt_injection_blocked": False,
        "sources": [{"title": s["title"], "citation": s["citation"]} for s in retrieved],
        "disclaimer": MEDICAL_DISCLAIMER_TA if language == "ta" else MEDICAL_DISCLAIMER_EN,
    }

