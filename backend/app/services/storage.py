from dataclasses import dataclass
import hashlib
from pathlib import Path
import uuid

from fastapi import HTTPException, status

from app.core.config import get_settings
from app.security.crypto import decrypt_bytes, encrypt_bytes

ALLOWED_SIGNATURES: dict[str, tuple[bytes, ...]] = {
    "application/pdf": (b"%PDF-",),
    "image/png": (b"\x89PNG\r\n\x1a\n",),
    "image/jpeg": (b"\xff\xd8\xff",),
}

_MALICIOUS_MARKERS = (
    b"X5O!P%@AP[4\\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*",
    b"<script",
    b"/JavaScript",
    b"/JS ",
    b"\x7fELF",
)


@dataclass
class ValidatedUpload:
    detected_mime: str
    sha256_checksum: str
    size_bytes: int
    malware_scan_status: str


def validate_medical_file(content: bytes, claimed_mime: str | None = None) -> ValidatedUpload:
    settings = get_settings()
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024

    if not content:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty.")
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds maximum allowed size of {settings.MAX_UPLOAD_SIZE_MB} MB.",
        )

    detected_mime: str | None = None
    for mime, prefixes in ALLOWED_SIGNATURES.items():
        if any(content.startswith(p) for p in prefixes):
            detected_mime = mime
            break

    if not detected_mime:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Unsupported or invalid file signature. Only authentic PDF, PNG, and JPEG files are permitted.",
        )

    if claimed_mime and claimed_mime != "application/octet-stream" and claimed_mime != detected_mime:
        # Allow image/jpg alias for image/jpeg
        if not (claimed_mime == "image/jpg" and detected_mime == "image/jpeg"):
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail="File content signature does not match declared MIME type.",
            )

    # Malware / active-script heuristic scan
    if content.startswith(b"MZ") or any(marker in content for marker in _MALICIOUS_MARKERS):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="File rejected by security scanner due to suspicious or active content.",
        )

    return ValidatedUpload(
        detected_mime=detected_mime,
        sha256_checksum=hashlib.sha256(content).hexdigest(),
        size_bytes=len(content),
        malware_scan_status="clean",
    )


class PrivateStorageService:
    """Encrypted private object storage supporting local development storage and S3-compatible interface."""

    def save_encrypted(self, raw_bytes: bytes) -> str:
        settings = get_settings()
        object_key = f"{uuid.uuid4().hex}.enc"
        encrypted = encrypt_bytes(raw_bytes)

        if settings.STORAGE_BACKEND == "s3":
            # S3 interface hook (requires boto3 and bucket env credentials in production)
            raise RuntimeError("S3 backend configured without boto3 client initialized.")

        target_path: Path = settings.resolved_storage_path / object_key
        target_path.write_bytes(encrypted)
        return object_key

    def load_decrypted(self, object_key: str) -> bytes:
        settings = get_settings()
        # Prevent path traversal by enforcing strict hex filename
        safe_name = Path(object_key).name
        if safe_name != object_key or ".." in object_key:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid storage key.")

        target_path: Path = settings.resolved_storage_path / safe_name
        if not target_path.exists():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Stored document object not found.")

        encrypted = target_path.read_bytes()
        return decrypt_bytes(encrypted)


storage_service = PrivateStorageService()

