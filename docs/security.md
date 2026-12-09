# UnifiedCare AI — Security Architecture & OWASP ASVS Alignment

## 1. Authentication & Session Management

- **Password Hashing**: Argon2id (`time_cost=3, memory_cost=65536, parallelism=4`) via `argon2-cffi`. Plaintext passwords are never stored or logged.
- **Multi-Factor Authentication (MFA)**: TOTP-based 2FA (`pyotp`) with encrypted secret storage at rest (`mfa_secret_encrypted`) and dedicated short-lived `mfa_challenge` JWT tokens prior to full session issuance.
- **Session Lifecycle**: Refresh tokens are hashed with SHA-256 (`user_sessions.refresh_token_hash`), support token rotation on `/auth/refresh`, and are revoked immediately on `/auth/logout`, password reset, or admin account suspension.
- **Password Reset**: Single-use, time-expiring tokens stored hashed (`password_reset_tokens`) that invalidate all active user sessions upon confirmation.
- **Brute-Force Protection**: Sliding-window rate limiting on `/auth/login` keyed by client IP + normalised email, returning HTTP `429` with `Retry-After`.

## 2. Authorisation & Clinical Record Integrity

Every sensitive API endpoint enforces backend permission checks (never trusting frontend UI visibility):

1. **Unverified Doctors Blocked**: `require_verified_doctor` rejects doctors unless `verification_status == "approved"`.
2. **Relationship-Scoped Access**: `assert_patient_access` requires an active `doctor_patient_relationships` row or valid `consent_records` grant.
3. **Hospital Isolation**: Hospital administrators may access patient records only when an active admission or hospital-scoped consent exists.
4. **System Admin Clinical Isolation**: System administrators are explicitly denied access (`403`) to patient EHRs and cannot alter clinical records.
5. **Non-Overwritable Clinical Records & Prescriptions**:
   - Creating a clinical record generates `version_number=1` in both `medical_records` and `medical_record_versions` with an HMAC-SHA256 clinician signature.
   - Amendments require `assert_doctor_record_amendment_authority`: only the `creator_doctor_id` or an explicitly delegated doctor (`authorised_editor_doctor_id` / `delegated_from_doctor_id`) can amend. Same-hospital colleagues without delegation receive `403`.
   - Amending a prescription marks the old row `amended` and inserts a new linked version row (`parent_prescription_id`), preserving complete version history.
   - Patients can submit `record_correction_requests` without altering clinical content directly.

## 3. Encrypted Document Storage & Secure Downloads

- Rejects spoofed extensions by verifying raw file magic bytes (`%PDF-`, PNG header, JPEG header) and comparing against declared MIME types.
- Enforces upload size limits (`MAX_UPLOAD_SIZE_MB`) and scans for executable headers (`MZ`, `\x7fELF`), EICAR signatures, and embedded `<script>` / `/JavaScript` markers.
- Encrypts uploaded binaries at rest using Fernet symmetric encryption and random UUID object keys inside `storage/private/` (outside any static web root).
- Downloads require a short-lived HMAC-signed URL (`/documents/{id}/download-link` -> `/documents/{id}/download?token=...&expires=...&uid=...`) bound to the requesting user ID and re-checked against patient access permissions.

## 4. Append-Only Audit Logging & PostgreSQL RLS

- `audit_logs` records authentication attempts, EHR views, record/prescription creations and amendments, document uploads/downloads, consent changes, access denials (`403`), and admin security actions.
- Sensitive metadata keys (`password`, `token`, `secret`) are automatically redacted prior to persistence.
- When running on PostgreSQL, Alembic migration `0001_initial_schema` enables Row-Level Security (`medical_records`, `prescriptions`) and DB rules preventing `UPDATE`/`DELETE` on `audit_logs`.

## 5. AI Safety Guardrails

- **Non-Diagnostic Enforcement**: Risk indicator outputs explicitly set `diagnostic_claim: false` and require clinician review for abnormal alerts.
- **Emergency Triage Escalation**: Detects chest pain, breathing difficulty, stroke signs, severe bleeding, or self-harm keywords (English & Tamil) and escalates immediately to emergency services (`108` / `112`).
- **Prompt-Injection Defence**: Blocks attempts to override system instructions or elicit medication dosage changes.
- **No Fabrication**: Summaries cite exact record IDs/dates and explicitly report missing EHR fields under `data_completeness_gaps`.

