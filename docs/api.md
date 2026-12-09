# UnifiedCare AI — REST API Reference

Base prefix: `/api/v1` (Interactive OpenAPI docs available at `/api/v1/docs` when backend is running).

## Authentication (`/auth`)
- `POST /auth/register/patient` — Register patient account & profile
- `POST /auth/register/doctor` — Register doctor account (status starts `pending` verification)
- `POST /auth/register/hospital` — Register hospital admin & institution
- `POST /auth/login` — Argon2id credential login (rate-limited; returns JWT or `mfa_challenge`)
- `POST /auth/mfa/verify` — Complete TOTP MFA login challenge
- `POST /auth/mfa/setup` & `POST /auth/mfa/confirm` — Configure TOTP authenticator
- `POST /auth/refresh` — Rotate refresh token and issue new access token
- `POST /auth/logout` — Revoke current session
- `POST /auth/password-reset/request` & `POST /auth/password-reset/confirm` — Single-use expiring password reset
- `GET /auth/me` & `PATCH /auth/me` — Read/update current user & patient emergency profile

## Electronic Health Records & Prescriptions
- `GET /patients/me/ehr` & `GET /patients/{patient_id}/ehr` — Consolidated EHR + chronological timeline
- `POST /medical-records` — Verified doctor creates signed clinical record (`v1`)
- `POST /medical-records/{record_id}/amend` — Author/delegated doctor appends new immutable version
- `POST /medical-records/{record_id}/delegate` — Creator doctor delegates amendment authority
- `POST /medical-records/{record_id}/correction-requests` — Patient requests correction
- `POST /correction-requests/{request_id}/review` — Authorised doctor reviews correction request
- `POST /prescriptions` — Verified doctor issues signed prescription (`v1`)
- `POST /prescriptions/{prescription_id}/amend` — Author/delegated doctor creates new prescription version
- `GET /prescriptions/group/{group_id}` — Retrieve full version history for a prescription
- `POST /consultations`, `POST /diagnoses`, `POST /allergies`, `POST /vitals`, `POST /lab-results`

## Encrypted Documents (`/documents`)
- `POST /documents/upload` — Validate magic bytes, scan, encrypt at rest, store privately
- `GET /documents/patient/{patient_id}` — List authorised patient documents
- `GET /documents/{document_id}/download-link` — Issue short-lived HMAC-signed download URL
- `GET /documents/{document_id}/download` — Verify signature/expiry/permissions and stream decrypted file

## Care Coordination, Portals & Admin
- `GET /doctors/verified`, `GET /doctors/me/patients`, `PUT /doctors/me/availability`
- `GET /appointments`, `POST /appointments`, `PATCH /appointments/{id}`
- `GET /consent/me`, `POST /consent`, `POST /consent/{id}/revoke`
- `GET /patients/{patient_id}/audit-log`
- `GET /messages`, `POST /messages`, `GET /notifications`, `POST /notifications/{id}/read`
- `GET /reminders`, `POST /reminders`, `POST /reminders/{id}/complete`
- `GET /hospital/overview`, `/hospital/departments`, `/hospital/doctors`, `/hospital/admissions`, `/hospital/admissions/{id}/discharge`
- `GET /admin/overview`, `/admin/users`, `/admin/doctor-verifications`, `/admin/hospitals`, `/admin/security-events`, `/admin/roles`, `/admin/configs`

## AI Healthcare Intelligence & Preventive Care
- `GET /ai/patients/{patient_id}/summary` — Traceable EHR summary
- `POST /ai/summaries/{summary_id}/review` — Clinician human-in-the-loop review confirmation
- `GET /ai/patients/{patient_id}/risk-indicators` — Explainable non-diagnostic trend & threshold indicators
- `POST /ai/assistant` — Bilingual educational assistant with RAG citations, injection defense & emergency escalation
- `GET /preventive-care/patient/{patient_id}`, `POST /preventive-care`, `POST /preventive-care/{plan_id}/review`
- `GET /education/articles` — Bilingual English/Tamil preventive health articles

