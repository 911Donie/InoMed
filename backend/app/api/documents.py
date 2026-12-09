from datetime import date, datetime, timezone
import time
import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, Response, UploadFile, status
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.clinical import MedicalDocument
from app.models.enums import DocumentOrigin, UserRole
from app.models.organization import Doctor, Hospital, Patient
from app.models.user import User
from app.security.crypto import sign_download_url, verify_download_signature
from app.security.permissions import (
    assert_patient_access,
    get_client_ip,
    get_current_user,
    require_verified_doctor,
)
from app.services.audit import log_audit_event
from app.services.storage import storage_service, validate_medical_file

router = APIRouter(prefix="/documents", tags=["Medical Documents"])


@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload_medical_document(
    request: Request,
    patient_id: uuid.UUID = Form(...),
    title: str = Form(..., min_length=2, max_length=255),
    category: str = Form(..., min_length=2, max_length=64),
    report_date: date | None = Form(default=None),
    notes: str | None = Form(default=None),
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ip = get_client_ip(request)
    # Enforce authorisation
    if user.role == UserRole.DOCTOR.value:
        doctor = require_verified_doctor(request, user=user, db=db)
        patient = assert_patient_access(db, user=user, patient_id=patient_id, request=request, require_write=True)
        origin = DocumentOrigin.CLINICIAN_VERIFIED.value
        creator_doctor_id = doctor.id
        hospital_id = doctor.hospital_id
    elif user.role == UserRole.HOSPITAL_ADMIN.value:
        # Hospital can upload authorised hospital reports only if active care relationship/admission exists
        patient = assert_patient_access(db, user=user, patient_id=patient_id, request=request, require_write=False)
        hospital = db.query(Hospital).filter(Hospital.admin_user_id == user.id).first()
        origin = DocumentOrigin.HOSPITAL_VERIFIED.value
        creator_doctor_id = None
        hospital_id = hospital.id if hospital else None
    elif user.role == UserRole.PATIENT.value:
        patient = assert_patient_access(db, user=user, patient_id=patient_id, request=request, require_write=False)
        origin = DocumentOrigin.PATIENT_SUBMITTED.value
        creator_doctor_id = None
        hospital_id = None
    else:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Role is not permitted to upload medical documents.")

    raw_bytes = await file.read()
    validated = validate_medical_file(raw_bytes, claimed_mime=file.content_type)
    object_key = storage_service.save_encrypted(raw_bytes)

    doc = MedicalDocument(
        patient_id=patient.id,
        uploaded_by_user_id=user.id,
        creator_doctor_id=creator_doctor_id,
        hospital_id=hospital_id,
        document_origin=origin,
        category=category,
        title=title.strip(),
        original_filename=(file.filename or "document")[:200],
        storage_object_key=object_key,
        mime_type=validated.detected_mime,
        file_size_bytes=validated.size_bytes,
        sha256_checksum=validated.sha256_checksum,
        is_encrypted=True,
        malware_scan_status=validated.malware_scan_status,
        report_date=report_date,
        notes=notes,
        is_demo=patient.is_demo,
    )
    db.add(doc)
    db.flush()

    log_audit_event(
        db,
        actor_user_id=user.id,
        actor_role=user.role,
        patient_id=patient.id,
        event_type="document_upload",
        resource_type="medical_document",
        resource_id=doc.id,
        action="upload_encrypted_document",
        outcome="success",
        ip_address=ip,
        metadata={"origin": origin, "mime_type": validated.detected_mime, "size_bytes": validated.size_bytes},
    )
    db.commit()
    db.refresh(doc)

    return {
        "id": str(doc.id),
        "title": doc.title,
        "category": doc.category,
        "document_origin": doc.document_origin,
        "mime_type": doc.mime_type,
        "file_size_bytes": doc.file_size_bytes,
        "is_encrypted": doc.is_encrypted,
        "malware_scan_status": doc.malware_scan_status,
        "created_at": doc.created_at.isoformat(),
    }


@router.get("/patient/{patient_id}")
def list_patient_documents(
    patient_id: uuid.UUID,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    patient = assert_patient_access(db, user=user, patient_id=patient_id, request=request, require_write=False)
    docs = (
        db.query(MedicalDocument)
        .filter(MedicalDocument.patient_id == patient.id)
        .order_by(desc(MedicalDocument.created_at))
        .all()
    )
    return [
        {
            "id": str(d.id),
            "title": d.title,
            "category": d.category,
            "document_origin": d.document_origin,
            "mime_type": d.mime_type,
            "file_size_bytes": d.file_size_bytes,
            "report_date": d.report_date.isoformat() if d.report_date else None,
            "notes": d.notes,
            "is_encrypted": d.is_encrypted,
            "created_at": d.created_at.isoformat(),
        }
        for d in docs
    ]


@router.get("/{document_id}/download-link")
def create_short_lived_download_link(
    document_id: uuid.UUID,
    request: Request,
    ttl_seconds: int = Query(default=120, ge=30, le=300),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = db.get(MedicalDocument, document_id)
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

    assert_patient_access(db, user=user, patient_id=doc.patient_id, request=request, require_write=False)
    expires_ts = int(time.time()) + ttl_seconds
    sig = sign_download_url(str(doc.id), str(user.id), expires_ts)

    return {
        "document_id": str(doc.id),
        "expires_at": expires_ts,
        "download_path": f"/documents/{doc.id}/download?token={sig}&expires={expires_ts}&uid={user.id}",
    }


@router.get("/{document_id}/download")
def download_document(
    document_id: uuid.UUID,
    request: Request,
    token: str = Query(...),
    expires: int = Query(...),
    uid: uuid.UUID = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ip = get_client_ip(request)
    if uid != user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Download link is bound to a different user.")
    if int(time.time()) > expires:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Authorised download link has expired.")
    if not verify_download_signature(str(document_id), str(user.id), expires, token):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid download link signature.")

    doc = db.get(MedicalDocument, document_id)
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

    assert_patient_access(db, user=user, patient_id=doc.patient_id, request=request, require_write=False)
    plaintext = storage_service.load_decrypted(doc.storage_object_key)

    log_audit_event(
        db,
        actor_user_id=user.id,
        actor_role=user.role,
        patient_id=doc.patient_id,
        event_type="document_download",
        resource_type="medical_document",
        resource_id=doc.id,
        action="download_decrypted_document",
        outcome="success",
        ip_address=ip,
    )
    db.commit()

    ext = ".pdf" if doc.mime_type == "application/pdf" else (".png" if doc.mime_type == "image/png" else ".jpg")
    safe_filename = f"unifiedcare_{doc.id}{ext}"
    return Response(
        content=plaintext,
        media_type=doc.mime_type,
        headers={
            "Content-Disposition": f'attachment; filename="{safe_filename}"',
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store",
        },
    )

