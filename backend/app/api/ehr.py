from datetime import datetime, timedelta, timezone
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import desc, or_
from sqlalchemy.orm import Session

from app.care.interactions import check_new_medicine
from app.api.features import derive_slots
from app.database.session import get_db
from app.models.clinical import (
    Allergy,
    Consultation,
    Diagnosis,
    LaboratoryResult,
    MedicalDocument,
    MedicalRecord,
    MedicalRecordVersion,
    Medication,
    Prescription,
    PrescriptionItem,
    RecordCorrectionRequest,
    Vaccination,
    VitalMeasurement,
)
from app.models.features import MedicationDoseLog
from app.models.enums import PrescriptionStatus, RecordStatus, RelationshipStatus, UserRole
from app.models.organization import Doctor, HospitalAdmission, Patient
from app.models.relationship import DoctorPatientRelationship
from app.models.user import User
from app.schemas.clinical import (
    AllergyCreate,
    ConsultationCreate,
    CorrectionRequestCreate,
    CorrectionRequestOut,
    CorrectionRequestReview,
    DiagnosisCreate,
    LabResultCreate,
    MedicalRecordAmend,
    MedicalRecordCreate,
    MedicalRecordDelegateRequest,
    MedicalRecordOut,
    PrescriptionAmend,
    PrescriptionCreate,
    PrescriptionOut,
    VitalMeasurementCreate,
)
from app.security.crypto import compute_record_signature
from app.security.permissions import (
    assert_doctor_record_amendment_authority,
    assert_patient_access,
    get_client_ip,
    get_current_user,
    require_roles,
    require_verified_doctor,
)
from app.services.audit import log_audit_event

router = APIRouter(tags=["Electronic Health Records & Prescriptions"])


def _doctor_name_map(db: Session, doctor_ids: set[uuid.UUID]) -> dict[uuid.UUID, str]:
    if not doctor_ids:
        return {}
    rows = db.query(Doctor.id, User.full_name).join(User, Doctor.user_id == User.id).filter(Doctor.id.in_(doctor_ids)).all()
    return {doc_id: name for doc_id, name in rows}


def _serialize_medical_record(rec: MedicalRecord, doc_names: dict[uuid.UUID, str]) -> MedicalRecordOut:
    out = MedicalRecordOut.model_validate(rec)
    out.creator_doctor_name = doc_names.get(rec.creator_doctor_id)
    return out


def _serialize_prescription(rx: Prescription, doc_names: dict[uuid.UUID, str]) -> PrescriptionOut:
    out = PrescriptionOut.model_validate(rx)
    out.creator_doctor_name = doc_names.get(rx.creator_doctor_id)
    return out


@router.get("/patients/me/ehr")
def get_my_ehr(request: Request, user: User = Depends(require_roles(UserRole.PATIENT)), db: Session = Depends(get_db)):
    patient = db.query(Patient).filter(Patient.user_id == user.id).first()
    if not patient:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient profile not found.")
    return get_patient_ehr(patient.id, request, user, db)


@router.get("/patients/{patient_id}/ehr")
def get_patient_ehr(
    patient_id: uuid.UUID,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    patient = assert_patient_access(db, user=user, patient_id=patient_id, request=request, require_write=False)
    patient_user = db.get(User, patient.user_id)

    records = (
        db.query(MedicalRecord)
        .filter(MedicalRecord.patient_id == patient.id)
        .order_by(desc(MedicalRecord.created_at))
        .all()
    )
    prescriptions = (
        db.query(Prescription)
        .filter(Prescription.patient_id == patient.id)
        .order_by(desc(Prescription.created_at))
        .all()
    )
    consultations = (
        db.query(Consultation)
        .filter(Consultation.patient_id == patient.id)
        .order_by(desc(Consultation.consultation_date))
        .all()
    )
    diagnoses = db.query(Diagnosis).filter(Diagnosis.patient_id == patient.id).order_by(desc(Diagnosis.diagnosed_date)).all()
    allergies = db.query(Allergy).filter(Allergy.patient_id == patient.id).all()
    medications = db.query(Medication).filter(Medication.patient_id == patient.id).order_by(desc(Medication.start_date)).all()
    vitals = db.query(VitalMeasurement).filter(VitalMeasurement.patient_id == patient.id).order_by(VitalMeasurement.measured_at).all()
    labs = db.query(LaboratoryResult).filter(LaboratoryResult.patient_id == patient.id).order_by(desc(LaboratoryResult.collected_at)).all()
    vaccinations = db.query(Vaccination).filter(Vaccination.patient_id == patient.id).order_by(desc(Vaccination.administered_date)).all()
    documents = db.query(MedicalDocument).filter(MedicalDocument.patient_id == patient.id).order_by(desc(MedicalDocument.created_at)).all()
    admissions = db.query(HospitalAdmission).filter(HospitalAdmission.patient_id == patient.id).order_by(desc(HospitalAdmission.admitted_at)).all()
    corrections = db.query(RecordCorrectionRequest).filter(RecordCorrectionRequest.patient_id == patient.id).order_by(desc(RecordCorrectionRequest.created_at)).all()

    doc_ids = {r.creator_doctor_id for r in records} | {p.creator_doctor_id for p in prescriptions} | {c.doctor_id for c in consultations} | {d.doctor_id for d in diagnoses}
    doc_names = _doctor_name_map(db, doc_ids)

    log_audit_event(
        db,
        actor_user_id=user.id,
        actor_role=user.role,
        patient_id=patient.id,
        event_type="ehr_view",
        resource_type="patient_ehr",
        resource_id=patient.id,
        action="view_consolidated_ehr",
        outcome="success",
        ip_address=get_client_ip(request),
    )
    db.commit()

    timeline = []
    for c in consultations:
        timeline.append({
            "id": str(c.id),
            "event_type": "consultation",
            "date": c.consultation_date.isoformat(),
            "title": c.chief_complaint,
            "subtitle": f"Dr. {doc_names.get(c.doctor_id, 'Clinician')}",
            "details": c.assessment or c.clinical_notes,
        })
    for r in records:
        timeline.append({
            "id": str(r.id),
            "event_type": f"record_{r.record_type}",
            "date": r.created_at.isoformat(),
            "title": r.title,
            "subtitle": f"v{r.version_number} • Dr. {doc_names.get(r.creator_doctor_id, 'Clinician')}",
            "details": r.summary,
        })
    for p in prescriptions:
        timeline.append({
            "id": str(p.id),
            "event_type": "prescription",
            "date": p.created_at.isoformat(),
            "title": f"Prescription v{p.version_number} ({p.status})",
            "subtitle": f"Dr. {doc_names.get(p.creator_doctor_id, 'Clinician')}",
            "details": ", ".join(f"{i.medication_name} {i.dosage}" for i in p.items),
        })
    for l in labs:
        timeline.append({
            "id": str(l.id),
            "event_type": "lab_result",
            "date": l.collected_at.isoformat(),
            "title": f"{l.test_name}: {l.result_text} {l.unit or ''}".strip(),
            "subtitle": l.lab_name or "Laboratory",
            "details": "Abnormal flag" if l.is_abnormal else "Within reference range",
        })
    for v in vaccinations:
        timeline.append({
            "id": str(v.id),
            "event_type": "vaccination",
            "date": f"{v.administered_date.isoformat()}T00:00:00+00:00",
            "title": f"Vaccine: {v.vaccine_name} (Dose {v.dose_number})",
            "subtitle": v.administered_by or "Immunisation Centre",
            "details": f"Next due: {v.next_due_date.isoformat()}" if v.next_due_date else "Completed",
        })
    for adm in admissions:
        timeline.append({
            "id": str(adm.id),
            "event_type": "hospital_admission",
            "date": adm.admitted_at.isoformat(),
            "title": f"Admission ({adm.status}): {adm.admission_reason}",
            "subtitle": adm.ward_bed or "Inpatient Ward",
            "details": adm.discharge_summary or "Active inpatient care",
        })
    timeline.sort(key=lambda x: x["date"], reverse=True)

    return {
        "patient": {
            "id": str(patient.id),
            "user_id": str(patient.user_id),
            "full_name": patient_user.full_name if patient_user else "Unknown",
            "email": patient_user.email if patient_user else None,
            "phone_number": patient_user.phone_number if patient_user else None,
            "medical_record_number": patient.medical_record_number,
            "date_of_birth": patient.date_of_birth.isoformat() if patient.date_of_birth else None,
            "biological_sex": patient.biological_sex,
            "blood_group": patient.blood_group,
            "address": patient.address,
            "district": patient.district,
            "emergency_contact_name": patient.emergency_contact_name,
            "emergency_contact_phone": patient.emergency_contact_phone,
            "emergency_contact_relation": patient.emergency_contact_relation,
            "family_history_notes": patient.family_history_notes,
            "lifestyle_factors": patient.lifestyle_factors or {},
            "is_demo": patient.is_demo,
        },
        "allergies": [
            {
                "id": str(a.id),
                "allergen": a.allergen,
                "reaction": a.reaction,
                "severity": a.severity,
                "is_active": a.is_active,
                "recorded_at": a.recorded_at.isoformat(),
            }
            for a in allergies
        ],
        "diagnoses": [
            {
                "id": str(d.id),
                "icd10_code": d.icd10_code,
                "condition_name": d.condition_name,
                "severity": d.severity,
                "clinical_status": d.clinical_status,
                "diagnosed_date": d.diagnosed_date.isoformat(),
                "doctor_name": doc_names.get(d.doctor_id),
                "notes": d.notes,
            }
            for d in diagnoses
        ],
        "medications": [
            {
                "id": str(m.id),
                "medication_name": m.medication_name,
                "dosage": m.dosage,
                "frequency": m.frequency,
                "start_date": m.start_date.isoformat(),
                "end_date": m.end_date.isoformat() if m.end_date else None,
                "is_current": m.is_current,
            }
            for m in medications
        ],
        "consultations": [
            {
                "id": str(c.id),
                "doctor_id": str(c.doctor_id),
                "doctor_name": doc_names.get(c.doctor_id),
                "chief_complaint": c.chief_complaint,
                "clinical_notes": c.clinical_notes,
                "assessment": c.assessment,
                "treatment_plan": c.treatment_plan,
                "follow_up_date": c.follow_up_date.isoformat() if c.follow_up_date else None,
                "consultation_date": c.consultation_date.isoformat(),
            }
            for c in consultations
        ],
        "medical_records": [_serialize_medical_record(r, doc_names).model_dump(mode="json") for r in records],
        "prescriptions": [_serialize_prescription(p, doc_names).model_dump(mode="json") for p in prescriptions],
        "laboratory_results": [
            {
                "id": str(l.id),
                "test_name": l.test_name,
                "test_category": l.test_category,
                "result_value": l.result_value,
                "result_text": l.result_text,
                "unit": l.unit,
                "reference_range_low": l.reference_range_low,
                "reference_range_high": l.reference_range_high,
                "reference_range_text": l.reference_range_text,
                "is_abnormal": l.is_abnormal,
                "lab_name": l.lab_name,
                "collected_at": l.collected_at.isoformat(),
            }
            for l in labs
        ],
        "vital_measurements": [
            {
                "id": str(v.id),
                "systolic_bp": v.systolic_bp,
                "diastolic_bp": v.diastolic_bp,
                "heart_rate_bpm": v.heart_rate_bpm,
                "blood_glucose_mg_dl": v.blood_glucose_mg_dl,
                "total_cholesterol_mg_dl": v.total_cholesterol_mg_dl,
                "weight_kg": v.weight_kg,
                "height_cm": v.height_cm,
                "bmi": v.bmi,
                "spo2_percent": v.spo2_percent,
                "temperature_c": v.temperature_c,
                "source": v.source,
                "measured_at": v.measured_at.isoformat(),
            }
            for v in vitals
        ],
        "vaccinations": [
            {
                "id": str(v.id),
                "vaccine_name": v.vaccine_name,
                "dose_number": v.dose_number,
                "administered_date": v.administered_date.isoformat(),
                "next_due_date": v.next_due_date.isoformat() if v.next_due_date else None,
                "administered_by": v.administered_by,
            }
            for v in vaccinations
        ],
        "documents": [
            {
                "id": str(d.id),
                "title": d.title,
                "category": d.category,
                "document_origin": d.document_origin,
                "mime_type": d.mime_type,
                "file_size_bytes": d.file_size_bytes,
                "report_date": d.report_date.isoformat() if d.report_date else None,
                "is_encrypted": d.is_encrypted,
                "malware_scan_status": d.malware_scan_status,
                "created_at": d.created_at.isoformat(),
            }
            for d in documents
        ],
        "admissions": [
            {
                "id": str(a.id),
                "ward_bed": a.ward_bed,
                "admission_reason": a.admission_reason,
                "status": a.status,
                "admitted_at": a.admitted_at.isoformat(),
                "discharged_at": a.discharged_at.isoformat() if a.discharged_at else None,
                "discharge_summary": a.discharge_summary,
            }
            for a in admissions
        ],
        "correction_requests": [CorrectionRequestOut.model_validate(cr).model_dump(mode="json") for cr in corrections],
        "timeline": timeline,
    }


@router.post("/medical-records", response_model=MedicalRecordOut, status_code=status.HTTP_201_CREATED)
def create_medical_record(
    payload: MedicalRecordCreate,
    request: Request,
    doctor: Doctor = Depends(require_verified_doctor),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    patient = assert_patient_access(db, user=user, patient_id=payload.patient_id, request=request, require_write=True)

    sig = compute_record_signature({
        "patient_id": str(patient.id),
        "doctor_id": str(doctor.id),
        "title": payload.title,
        "summary": payload.summary,
        "version": 1,
    })

    rec = MedicalRecord(
        patient_id=patient.id,
        creator_doctor_id=doctor.id,
        hospital_id=doctor.hospital_id,
        consultation_id=payload.consultation_id,
        record_type=payload.record_type,
        title=payload.title,
        summary=payload.summary,
        clinical_content=payload.clinical_content,
        version_number=1,
        status=RecordStatus.FINALISED.value,
        digital_signature_status="clinician_signed",
        signature_hash=sig,
        is_demo=patient.is_demo,
    )
    db.add(rec)
    db.flush()

    ver = MedicalRecordVersion(
        medical_record_id=rec.id,
        version_number=1,
        editor_doctor_id=doctor.id,
        title=rec.title,
        summary=rec.summary,
        clinical_content=rec.clinical_content,
        amendment_reason="Initial clinical record creation",
        signature_hash=sig,
    )
    db.add(ver)

    log_audit_event(
        db,
        actor_user_id=user.id,
        actor_role=user.role,
        patient_id=patient.id,
        event_type="medical_record_create",
        resource_type="medical_record",
        resource_id=rec.id,
        action="create_record_v1",
        outcome="success",
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(rec)
    return _serialize_medical_record(rec, {doctor.id: user.full_name})


@router.post("/medical-records/{record_id}/amend", response_model=MedicalRecordOut)
def amend_medical_record(
    record_id: uuid.UUID,
    payload: MedicalRecordAmend,
    request: Request,
    doctor: Doctor = Depends(require_verified_doctor),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rec = db.get(MedicalRecord, record_id)
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Medical record not found.")

    assert_patient_access(db, user=user, patient_id=rec.patient_id, request=request, require_write=True)
    assert_doctor_record_amendment_authority(
        db,
        doctor=doctor,
        creator_doctor_id=rec.creator_doctor_id,
        authorised_editor_doctor_id=rec.authorised_editor_doctor_id,
        patient_id=rec.patient_id,
        user=user,
        resource_type="medical_record",
        resource_id=rec.id,
        request=request,
    )

    new_version_num = rec.version_number + 1
    new_title = payload.title or rec.title
    sig = compute_record_signature({
        "record_id": str(rec.id),
        "doctor_id": str(doctor.id),
        "title": new_title,
        "summary": payload.summary,
        "version": new_version_num,
    })

    # Never overwrite version history: append immutable snapshot and update head pointer
    ver = MedicalRecordVersion(
        medical_record_id=rec.id,
        version_number=new_version_num,
        editor_doctor_id=doctor.id,
        title=new_title,
        summary=payload.summary,
        clinical_content=payload.clinical_content,
        amendment_reason=payload.amendment_reason,
        signature_hash=sig,
    )
    db.add(ver)

    rec.title = new_title
    rec.summary = payload.summary
    rec.clinical_content = payload.clinical_content
    rec.version_number = new_version_num
    rec.status = RecordStatus.AMENDED.value
    rec.signature_hash = sig

    log_audit_event(
        db,
        actor_user_id=user.id,
        actor_role=user.role,
        patient_id=rec.patient_id,
        event_type="medical_record_amend",
        resource_type="medical_record",
        resource_id=rec.id,
        action=f"amend_record_v{new_version_num}",
        outcome="success",
        ip_address=get_client_ip(request),
        metadata={"amendment_reason": payload.amendment_reason},
    )
    db.commit()
    db.refresh(rec)
    doc_names = _doctor_name_map(db, {rec.creator_doctor_id})
    return _serialize_medical_record(rec, doc_names)


@router.post("/medical-records/{record_id}/delegate")
def delegate_record_authority(
    record_id: uuid.UUID,
    payload: MedicalRecordDelegateRequest,
    request: Request,
    doctor: Doctor = Depends(require_verified_doctor),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rec = db.get(MedicalRecord, record_id)
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Medical record not found.")
    if rec.creator_doctor_id != doctor.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the creator doctor may delegate amendment authority.")

    delegate_doc = db.get(Doctor, payload.delegate_doctor_id)
    if not delegate_doc or delegate_doc.verification_status != "approved":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Delegate doctor must exist and be verified.")

    rec.authorised_editor_doctor_id = delegate_doc.id
    # Ensure care relationship exists with explicit delegation provenance
    existing_rel = (
        db.query(DoctorPatientRelationship)
        .filter(
            DoctorPatientRelationship.doctor_id == delegate_doc.id,
            DoctorPatientRelationship.patient_id == rec.patient_id,
            DoctorPatientRelationship.status == RelationshipStatus.ACTIVE.value,
        )
        .first()
    )
    if not existing_rel:
        db.add(
            DoctorPatientRelationship(
                doctor_id=delegate_doc.id,
                patient_id=rec.patient_id,
                hospital_id=delegate_doc.hospital_id,
                relationship_type="delegated_care",
                can_view_records=True,
                can_create_records=True,
                delegated_from_doctor_id=doctor.id,
            )
        )

    log_audit_event(
        db,
        actor_user_id=user.id,
        actor_role=user.role,
        patient_id=rec.patient_id,
        event_type="medical_record_delegate",
        resource_type="medical_record",
        resource_id=rec.id,
        action="delegate_authorisation",
        outcome="success",
        ip_address=get_client_ip(request),
        metadata={"delegate_doctor_id": str(delegate_doc.id), "reason": payload.reason},
    )
    db.commit()
    return {"record_id": str(rec.id), "authorised_editor_doctor_id": str(delegate_doc.id)}


@router.post("/medical-records/{record_id}/correction-requests", response_model=CorrectionRequestOut, status_code=status.HTTP_201_CREATED)
def request_record_correction(
    record_id: uuid.UUID,
    payload: CorrectionRequestCreate,
    request: Request,
    user: User = Depends(require_roles(UserRole.PATIENT)),
    db: Session = Depends(get_db),
):
    rec = db.get(MedicalRecord, record_id)
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Medical record not found.")
    patient = assert_patient_access(db, user=user, patient_id=rec.patient_id, request=request, require_write=False)

    corr = RecordCorrectionRequest(
        medical_record_id=rec.id,
        patient_id=patient.id,
        requested_changes=payload.requested_changes,
    )
    db.add(corr)
    db.flush()

    log_audit_event(
        db,
        actor_user_id=user.id,
        actor_role=user.role,
        patient_id=patient.id,
        event_type="record_correction_request",
        resource_type="medical_record",
        resource_id=rec.id,
        action="submit_correction_request",
        outcome="success",
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(corr)
    return corr


@router.post("/correction-requests/{request_id}/review", response_model=CorrectionRequestOut)
def review_correction_request(
    request_id: uuid.UUID,
    payload: CorrectionRequestReview,
    request: Request,
    doctor: Doctor = Depends(require_verified_doctor),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    corr = db.get(RecordCorrectionRequest, request_id)
    if not corr:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Correction request not found.")
    assert_patient_access(db, user=user, patient_id=corr.patient_id, request=request, require_write=True)

    corr.status = payload.status
    corr.reviewed_by_doctor_id = doctor.id
    corr.reviewer_response = payload.reviewer_response
    db.commit()
    db.refresh(corr)
    return corr


def _stop_on_allergy(db: Session, patient_id: uuid.UUID, items, override_reason: str | None) -> list[str]:
    """Refuses to sign a medicine from a recorded allergy group unless the doctor gives a reason (kept in the audit log)."""
    allergies = [a for (a,) in db.query(Allergy.allergen).filter(Allergy.patient_id == patient_id, Allergy.is_active.is_(True))]
    conflicts = [f["doctor_message"] for i in items for f in check_new_medicine(i.medication_name, i.dosage, [], allergies) if f["severity"] == "stop"]
    if conflicts and not override_reason:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=" ".join(conflicts) + " Give a reason to continue.")
    return conflicts


@router.post("/prescriptions", response_model=PrescriptionOut, status_code=status.HTTP_201_CREATED)
def create_prescription(
    payload: PrescriptionCreate,
    request: Request,
    doctor: Doctor = Depends(require_verified_doctor),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    patient = assert_patient_access(db, user=user, patient_id=payload.patient_id, request=request, require_write=True)
    overridden = _stop_on_allergy(db, patient.id, payload.items, payload.safety_override_reason)

    sig = compute_record_signature({
        "patient_id": str(patient.id),
        "doctor_id": str(doctor.id),
        "items": [i.model_dump() for i in payload.items],
        "version": 1,
    })

    rx = Prescription(
        patient_id=patient.id,
        creator_doctor_id=doctor.id,
        consultation_id=payload.consultation_id,
        version_number=1,
        status=PrescriptionStatus.ACTIVE.value,
        diagnosis_reference=payload.diagnosis_reference,
        instructions=payload.instructions,
        valid_until=payload.valid_until,
        digital_signature_status="clinician_signed",
        signature_hash=sig,
        is_demo=patient.is_demo,
    )
    db.add(rx)
    db.flush()

    for item in payload.items:
        db.add(PrescriptionItem(prescription_id=rx.id, **item.model_dump()))
        db.add(
            Medication(
                patient_id=patient.id,
                prescription_id=rx.id,
                prescribed_by_doctor_id=doctor.id,
                medication_name=item.medication_name,
                dosage=item.dosage,
                frequency=item.frequency,
                start_date=datetime.now(timezone.utc).date(),
                is_current=True,
                is_demo=patient.is_demo,
            )
        )

    log_audit_event(
        db,
        actor_user_id=user.id,
        actor_role=user.role,
        patient_id=patient.id,
        event_type="prescription_create",
        resource_type="prescription",
        resource_id=rx.id,
        action="create_prescription_v1",
        outcome="success",
        ip_address=get_client_ip(request),
        metadata={"allergy_override": overridden, "override_reason": payload.safety_override_reason} if overridden else None,
    )
    db.commit()
    db.refresh(rx)
    return _serialize_prescription(rx, {doctor.id: user.full_name})


@router.post("/prescriptions/{prescription_id}/amend", response_model=PrescriptionOut, status_code=status.HTTP_201_CREATED)
def amend_prescription(
    prescription_id: uuid.UUID,
    payload: PrescriptionAmend,
    request: Request,
    doctor: Doctor = Depends(require_verified_doctor),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    original = db.get(Prescription, prescription_id)
    if not original:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Prescription not found.")

    assert_patient_access(db, user=user, patient_id=original.patient_id, request=request, require_write=True)
    assert_doctor_record_amendment_authority(
        db,
        doctor=doctor,
        creator_doctor_id=original.creator_doctor_id,
        authorised_editor_doctor_id=original.authorised_editor_doctor_id,
        patient_id=original.patient_id,
        user=user,
        resource_type="prescription",
        resource_id=original.id,
        request=request,
    )

    if original.status != PrescriptionStatus.ACTIVE.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only the current active prescription version can be amended.",
        )

    overridden = _stop_on_allergy(db, original.patient_id, payload.items, payload.safety_override_reason)

    # Mark original as amended (preserved immutably) and create a new version row
    original.status = PrescriptionStatus.AMENDED.value
    new_version = original.version_number + 1
    sig = compute_record_signature({
        "group_id": str(original.prescription_group_id),
        "doctor_id": str(doctor.id),
        "items": [i.model_dump() for i in payload.items],
        "version": new_version,
    })

    amended_rx = Prescription(
        prescription_group_id=original.prescription_group_id,
        parent_prescription_id=original.id,
        patient_id=original.patient_id,
        creator_doctor_id=original.creator_doctor_id,
        authorised_editor_doctor_id=doctor.id if doctor.id != original.creator_doctor_id else original.authorised_editor_doctor_id,
        consultation_id=original.consultation_id,
        version_number=new_version,
        status=PrescriptionStatus.ACTIVE.value,
        # None keeps the previous value; an empty string clears it (the editor always sends both)
        diagnosis_reference=(payload.diagnosis_reference.strip() or None) if payload.diagnosis_reference is not None else original.diagnosis_reference,
        instructions=(payload.instructions.strip() or None) if payload.instructions is not None else original.instructions,
        amendment_reason=payload.amendment_reason,
        valid_until=payload.valid_until or original.valid_until,
        digital_signature_status="clinician_signed",
        signature_hash=sig,
        is_demo=original.is_demo,
    )
    db.add(amended_rx)
    db.flush()

    new_items = [PrescriptionItem(prescription_id=amended_rx.id, **item.model_dump()) for item in payload.items]
    db.add_all(new_items)
    db.flush()

    # Doses the patient already ticked from today onwards stay ticked on the edited prescription
    # when the same medicine is still prescribed (the new version starts today).
    by_name = {}
    for it in new_items:
        by_name.setdefault(it.medication_name.strip().lower(), it)
    edit_day = (datetime.now(timezone.utc) - timedelta(minutes=payload.tz_offset_minutes)).date()
    for old in original.items:
        target = by_name.get(old.medication_name.strip().lower())
        if not target:
            continue
        allowed = set(derive_slots(target.frequency, target.timing_slots))
        for log in db.query(MedicationDoseLog).filter(
            MedicationDoseLog.prescription_item_id == old.id, MedicationDoseLog.dose_date >= edit_day
        ):
            if log.slot in allowed:
                log.prescription_item_id = target.id
            else:
                db.delete(log)

    log_audit_event(
        db,
        actor_user_id=user.id,
        actor_role=user.role,
        patient_id=original.patient_id,
        event_type="prescription_amend",
        resource_type="prescription",
        resource_id=amended_rx.id,
        action=f"amend_prescription_v{new_version}",
        outcome="success",
        ip_address=get_client_ip(request),
        metadata={
            "parent_prescription_id": str(original.id),
            "reason": payload.amendment_reason,
            **({"allergy_override": overridden, "override_reason": payload.safety_override_reason} if overridden else {}),
        },
    )
    db.commit()
    db.refresh(amended_rx)
    doc_names = _doctor_name_map(db, {amended_rx.creator_doctor_id})
    return _serialize_prescription(amended_rx, doc_names)


@router.get("/prescriptions/group/{group_id}", response_model=list[PrescriptionOut])
def get_prescription_history(
    group_id: uuid.UUID,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    versions = (
        db.query(Prescription)
        .filter(Prescription.prescription_group_id == group_id)
        .order_by(Prescription.version_number)
        .all()
    )
    if not versions:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Prescription group not found.")
    assert_patient_access(db, user=user, patient_id=versions[0].patient_id, request=request, require_write=False)
    doc_names = _doctor_name_map(db, {v.creator_doctor_id for v in versions})
    return [_serialize_prescription(v, doc_names) for v in versions]


@router.post("/consultations", status_code=status.HTTP_201_CREATED)
def create_consultation(
    payload: ConsultationCreate,
    request: Request,
    doctor: Doctor = Depends(require_verified_doctor),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    patient = assert_patient_access(db, user=user, patient_id=payload.patient_id, request=request, require_write=True)
    c = Consultation(
        patient_id=patient.id,
        doctor_id=doctor.id,
        hospital_id=doctor.hospital_id,
        appointment_id=payload.appointment_id,
        chief_complaint=payload.chief_complaint,
        clinical_notes=payload.clinical_notes,
        assessment=payload.assessment,
        treatment_plan=payload.treatment_plan,
        follow_up_date=payload.follow_up_date,
        is_demo=patient.is_demo,
    )
    db.add(c)
    db.flush()
    log_audit_event(
        db,
        actor_user_id=user.id,
        actor_role=user.role,
        patient_id=patient.id,
        event_type="consultation_create",
        resource_type="consultation",
        resource_id=c.id,
        action="create_consultation",
        outcome="success",
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {"id": str(c.id), "consultation_date": c.consultation_date.isoformat()}


@router.post("/diagnoses", status_code=status.HTTP_201_CREATED)
def create_diagnosis(
    payload: DiagnosisCreate,
    request: Request,
    doctor: Doctor = Depends(require_verified_doctor),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    patient = assert_patient_access(db, user=user, patient_id=payload.patient_id, request=request, require_write=True)
    d = Diagnosis(
        patient_id=patient.id,
        doctor_id=doctor.id,
        consultation_id=payload.consultation_id,
        icd10_code=payload.icd10_code,
        condition_name=payload.condition_name,
        severity=payload.severity,
        clinical_status=payload.clinical_status,
        diagnosed_date=payload.diagnosed_date,
        notes=payload.notes,
        is_demo=patient.is_demo,
    )
    db.add(d)
    db.commit()
    return {"id": str(d.id), "condition_name": d.condition_name}


@router.post("/allergies", status_code=status.HTTP_201_CREATED)
def create_allergy(
    payload: AllergyCreate,
    request: Request,
    doctor: Doctor = Depends(require_verified_doctor),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    patient = assert_patient_access(db, user=user, patient_id=payload.patient_id, request=request, require_write=True)
    a = Allergy(
        patient_id=patient.id,
        recorded_by_doctor_id=doctor.id,
        allergen=payload.allergen,
        reaction=payload.reaction,
        severity=payload.severity,
        recorded_at=payload.recorded_at,
        is_demo=patient.is_demo,
    )
    db.add(a)
    db.commit()
    return {"id": str(a.id), "allergen": a.allergen}


@router.post("/vitals", status_code=status.HTTP_201_CREATED)
def record_vitals(
    payload: VitalMeasurementCreate,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    patient = assert_patient_access(
        db,
        user=user,
        patient_id=payload.patient_id,
        request=request,
        require_write=(user.role == UserRole.DOCTOR.value),
    )
    bmi = None
    if payload.weight_kg and payload.height_cm and payload.height_cm > 0:
        h_m = payload.height_cm / 100.0
        bmi = round(payload.weight_kg / (h_m * h_m), 1)

    v = VitalMeasurement(
        patient_id=patient.id,
        recorded_by_user_id=user.id,
        systolic_bp=payload.systolic_bp,
        diastolic_bp=payload.diastolic_bp,
        heart_rate_bpm=payload.heart_rate_bpm,
        blood_glucose_mg_dl=payload.blood_glucose_mg_dl,
        total_cholesterol_mg_dl=payload.total_cholesterol_mg_dl,
        weight_kg=payload.weight_kg,
        height_cm=payload.height_cm,
        bmi=bmi,
        spo2_percent=payload.spo2_percent,
        temperature_c=payload.temperature_c,
        source=payload.source,
        is_demo=patient.is_demo,
    )
    db.add(v)
    db.commit()
    return {"id": str(v.id), "bmi": v.bmi, "measured_at": v.measured_at.isoformat()}


@router.post("/lab-results", status_code=status.HTTP_201_CREATED)
def add_lab_result(
    payload: LabResultCreate,
    request: Request,
    doctor: Doctor = Depends(require_verified_doctor),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    patient = assert_patient_access(db, user=user, patient_id=payload.patient_id, request=request, require_write=True)
    lab = LaboratoryResult(
        patient_id=patient.id,
        ordered_by_doctor_id=doctor.id,
        test_name=payload.test_name,
        test_category=payload.test_category,
        result_value=payload.result_value,
        result_text=payload.result_text,
        unit=payload.unit,
        reference_range_low=payload.reference_range_low,
        reference_range_high=payload.reference_range_high,
        reference_range_text=payload.reference_range_text,
        is_abnormal=payload.is_abnormal,
        lab_name=payload.lab_name,
        collected_at=payload.collected_at,
        is_demo=patient.is_demo,
    )
    db.add(lab)
    db.commit()
    return {"id": str(lab.id), "test_name": lab.test_name, "is_abnormal": lab.is_abnormal}

