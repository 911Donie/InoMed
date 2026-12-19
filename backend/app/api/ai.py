from datetime import datetime, timezone
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.ai.engine import (
    answer_healthcare_assistant,
    build_traceable_ehr_summary,
    compute_early_risk_indicators,
    generate_age_appropriate_preventive_suggestions,
)
from app.database.session import get_db
from app.models.care_and_ai import AIClinicalSummary, PreventiveCarePlan
from app.models.enums import PreventiveItemStatus, UserRole
from app.models.organization import Doctor, Patient
from app.models.user import User
from app.schemas.care import AIAssistantQuery, PreventivePlanCreate, PreventivePlanReview
from app.security.permissions import (
    assert_patient_access,
    get_client_ip,
    get_current_user,
    require_verified_doctor,
)
from app.services.audit import log_audit_event

router = APIRouter(tags=["AI Healthcare Intelligence & Preventive Care"])


@router.get("/ai/patients/{patient_id}/summary")
def get_ai_patient_summary(
    patient_id: uuid.UUID,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    patient = assert_patient_access(db, user=user, patient_id=patient_id, request=request, require_write=False)
    payload = build_traceable_ehr_summary(db, patient)

    doctor_id = None
    if user.role == UserRole.DOCTOR.value:
        doc = db.query(Doctor).filter(Doctor.user_id == user.id).first()
        doctor_id = doc.id if doc else None

    summary_record = AIClinicalSummary(
        patient_id=patient.id,
        generated_for_doctor_id=doctor_id,
        summary_payload=payload,
        provider_name="rule_based_traceable_summariser",
        clinician_reviewed=False,
    )
    db.add(summary_record)
    db.flush()

    log_audit_event(
        db,
        actor_user_id=user.id,
        actor_role=user.role,
        patient_id=patient.id,
        event_type="ai_summary_generate",
        resource_type="ai_clinical_summary",
        resource_id=summary_record.id,
        action="generate_traceable_summary",
        outcome="success",
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {
        "summary_id": str(summary_record.id),
        "clinician_reviewed": summary_record.clinician_reviewed,
        **payload,
    }


@router.get("/ai/patients/{patient_id}/report-review")
def get_report_review(
    patient_id: uuid.UUID,
    request: Request,
    doctor: Doctor = Depends(require_verified_doctor),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """The patient's uploaded reports with values read from them, what the patient is facing, and condition overviews."""
    from app.ai.reports import build_report_review

    patient = assert_patient_access(db, user=user, patient_id=patient_id, request=request, require_write=False)
    review = build_report_review(db, patient, user=user, doctor_id=doctor.id)
    log_audit_event(
        db,
        actor_user_id=user.id,
        actor_role=user.role,
        patient_id=patient.id,
        event_type="ai_report_review",
        resource_type="patient",
        resource_id=patient.id,
        action="generate_report_review",
        outcome="success",
        ip_address=get_client_ip(request),
        metadata={"documents": len(review["documents"]), "provider": review["provider"]},
    )
    db.commit()
    return review


@router.post("/ai/summaries/{summary_id}/review")
def mark_ai_summary_reviewed(
    summary_id: uuid.UUID,
    request: Request,
    doctor: Doctor = Depends(require_verified_doctor),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    summary = db.get(AIClinicalSummary, summary_id)
    if not summary:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="AI summary not found.")
    assert_patient_access(db, user=user, patient_id=summary.patient_id, request=request, require_write=False)

    summary.clinician_reviewed = True
    summary.reviewed_by_doctor_id = doctor.id
    summary.reviewed_at = datetime.now(timezone.utc)
    db.commit()
    return {"summary_id": str(summary.id), "clinician_reviewed": True, "reviewed_at": summary.reviewed_at.isoformat()}


@router.get("/ai/patients/{patient_id}/risk-indicators")
def get_early_risk_indicators(
    patient_id: uuid.UUID,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    patient = assert_patient_access(db, user=user, patient_id=patient_id, request=request, require_write=False)
    return compute_early_risk_indicators(db, patient)


@router.post("/ai/assistant")
def query_ai_assistant(
    payload: AIAssistantQuery,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    patient = None
    if payload.patient_id:
        patient = assert_patient_access(db, user=user, patient_id=payload.patient_id, request=request, require_write=False)
    elif user.role == UserRole.PATIENT.value:
        patient = db.query(Patient).filter(Patient.user_id == user.id).first()

    answer = answer_healthcare_assistant(
        db,
        question=payload.question,
        language=payload.language,
        user=user,
        patient=patient,
        history=[t.model_dump() for t in payload.history],
        tz_offset_minutes=payload.tz_offset_minutes,
    )
    db.commit()  # keeps the AI usage row, if an engine was asked
    return answer


# ---------------- PREVENTIVE CARE PLANS ----------------


@router.get("/preventive-care/patient/{patient_id}")
def get_preventive_care_plan(
    patient_id: uuid.UUID,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    patient = assert_patient_access(db, user=user, patient_id=patient_id, request=request, require_write=False)
    existing = (
        db.query(PreventiveCarePlan)
        .filter(PreventiveCarePlan.patient_id == patient.id)
        .order_by(desc(PreventiveCarePlan.created_at))
        .all()
    )
    existing_titles = {p.title_en for p in existing}
    suggestions = generate_age_appropriate_preventive_suggestions(patient, existing_titles, db)

    return {
        "plans": [
            {
                "id": str(p.id),
                "title_en": p.title_en,
                "title_ta": p.title_ta,
                "category": p.category,
                "description_en": p.description_en,
                "description_ta": p.description_ta,
                "recommended_frequency": p.recommended_frequency,
                "due_date": p.due_date.isoformat() if p.due_date else None,
                "status": p.status,
                "clinician_notes": p.clinician_notes,
                "source_guideline": p.source_guideline,
            }
            for p in existing
        ],
        "suggested_items": suggestions,
        "educational_disclaimer": "Preventive suggestions are educational and should be reviewed with a qualified doctor.",
    }


@router.post("/preventive-care", status_code=status.HTTP_201_CREATED)
def create_preventive_care_item(
    payload: PreventivePlanCreate,
    request: Request,
    doctor: Doctor = Depends(require_verified_doctor),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    patient = assert_patient_access(db, user=user, patient_id=payload.patient_id, request=request, require_write=True)
    item = PreventiveCarePlan(
        patient_id=patient.id,
        doctor_id=doctor.id,
        title_en=payload.title_en,
        title_ta=payload.title_ta,
        category=payload.category,
        description_en=payload.description_en,
        description_ta=payload.description_ta,
        recommended_frequency=payload.recommended_frequency,
        due_date=payload.due_date,
        status=PreventiveItemStatus.APPROVED.value,
        clinician_notes=payload.clinician_notes,
        is_demo=patient.is_demo,
    )
    db.add(item)
    db.commit()
    return {"id": str(item.id), "status": item.status}


@router.post("/preventive-care/{plan_id}/review")
def doctor_review_preventive_item(
    plan_id: uuid.UUID,
    payload: PreventivePlanReview,
    request: Request,
    doctor: Doctor = Depends(require_verified_doctor),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = db.get(PreventiveCarePlan, plan_id)
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Preventive care item not found.")
    assert_patient_access(db, user=user, patient_id=item.patient_id, request=request, require_write=True)

    item.status = payload.status
    item.doctor_id = doctor.id
    if payload.clinician_notes is not None:
        item.clinician_notes = payload.clinician_notes
    if payload.due_date is not None:
        item.due_date = payload.due_date
    db.commit()
    return {"id": str(item.id), "status": item.status}

