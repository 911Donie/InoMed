# UnifiedCare AI — Database Schema Documentation

All tables use UUID primary keys, explicit foreign-key constraints, timezone-aware UTC timestamps, and indexes on query-critical foreign keys and status fields.

## Core Tables

| Table | Purpose | Key Relationships / Constraints |
|---|---|---|
| `users` | Authentication & role identity (`patient`, `doctor`, `admin`, `hospital_admin`) | Unique `email`, Argon2id `password_hash`, `mfa_enabled` |
| `user_sessions` | Active refresh tokens & session revocation | FK `user_id -> users.id`, unique `refresh_token_hash` |
| `password_reset_tokens` | Single-use expiring password reset tokens | FK `user_id -> users.id`, `used_at`, `expires_at` |
| `hospitals` | Registered healthcare institutions & rural clinics | Unique `registration_number`, `verification_status` |
| `departments` | Hospital clinical departments | FK `hospital_id -> hospitals.id` |
| `patients` | Patient demographics & emergency contacts | Unique FK `user_id -> users.id`, unique `medical_record_number` |
| `doctors` | Clinician credentials, license, schedule | Unique FK `user_id -> users.id`, unique `medical_license_number` |
| `doctor_verification_requests` | Credential review queue for Admin/Hospital | FK `doctor_id -> doctors.id` |
| `doctor_patient_relationships` | Active care & delegated authority links | Indexed `(doctor_id, patient_id, status)`, `delegated_from_doctor_id` |
| `consent_records` | Patient-controlled data-sharing permissions | FK `patient_id`, optional `granted_to_doctor_id` / `granted_to_hospital_id` |
| `appointments` | Scheduled in-person, rural & teleconsultation visits | FK `patient_id`, `doctor_id`, `hospital_id` |
| `consultations` | Clinical encounter notes & follow-up plans | FK `patient_id`, `doctor_id`, `appointment_id` |
| `medical_records` | Author-owned clinical record head pointer | FK `creator_doctor_id`, `authorised_editor_doctor_id`, `version_number` |
| `medical_record_versions` | Immutable historical snapshots of every record version | Unique `(medical_record_id, version_number)` |
| `record_correction_requests` | Patient-submitted record correction workflow | FK `medical_record_id`, `patient_id` |
| `prescriptions` | Versioned digitally signed prescriptions | `prescription_group_id`, `parent_prescription_id`, `version_number` |
| `prescription_items` | Line-item medications for a prescription version | FK `prescription_id -> prescriptions.id` |
| `medical_documents` | Metadata for encrypted private files | Unique `storage_object_key`, `document_origin`, `sha256_checksum` |
| `laboratory_results` | Structured lab observations & abnormal flags | FK `patient_id`, `ordered_by_doctor_id` |
| `diagnoses` | ICD-10 coded clinical diagnoses | FK `patient_id`, `doctor_id` |
| `allergies` | Recorded patient allergies & reactions | FK `patient_id` |
| `medications` | Current & historical medication list | FK `patient_id`, `prescription_id` |
| `vital_measurements` | Longitudinal BP, glucose, cholesterol, BMI, SpO2 | FK `patient_id`, indexed `measured_at` |
| `vaccinations` | Immunisation history & due dates | FK `patient_id` |
| `preventive_care_plans` | Bilingual doctor-reviewed preventive checklist | FK `patient_id`, `doctor_id` |
| `health_reminders` | Medication, lab, follow-up & vaccine reminders | FK `patient_id` |
| `notifications` | Privacy-safe portal alerts (no clinical leaks) | FK `user_id` |
| `messages` | Encrypted participant-scoped clinical messages | FK `sender_user_id`, `recipient_user_id`, `patient_id` |
| `education_articles` | Bilingual (EN/TA) approved healthcare guidance | Unique `slug` |
| `ai_clinical_summaries` | Traceable AI summaries + doctor review status | FK `patient_id`, `reviewed_by_doctor_id` |
| `hospital_admissions` | Inpatient admission & discharge workflows | FK `hospital_id`, `patient_id` |
| `audit_logs` | Append-only security & clinical access events | Indexed `(patient_id, created_at)`, `(event_type, outcome)` |
| `system_configs` | Administrator operational configuration | PK `key` |

## Migrations

Database migrations are managed via **Alembic** in `backend/migrations/`. Run `alembic upgrade head` inside `backend/` to apply schema creation and PostgreSQL RLS rules.

