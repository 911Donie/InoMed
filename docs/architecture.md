# UnifiedCare AI — Architecture Documentation

## 1. System Overview

UnifiedCare AI is a multi-portal healthcare management and preventive care platform connecting **Patients**, **Verified Doctors**, **Hospitals**, and **System Administrators** around a single unified, version-controlled Electronic Health Record (EHR).

```
┌───────────────────────────┐       HTTPS / REST + Bearer JWT       ┌────────────────────────────────┐
│   React 18 + TypeScript   │ ────────────────────────────────────▶ │   FastAPI Application Layer    │
│   Vite + Tailwind +       │                                       │  - Auth & MFA (Argon2id/TOTP)  │
│   Recharts + TanStack     │ ◀──────────────────────────────────── │  - RBAC & Relationship Guard   │
└───────────────────────────┘                                       │  - Record Immutability Engine  │
                                                                    │  - AI Intelligence Engine      │
                                                                    └───────────────┬────────────────┘
                                                                                    │
                                                    ┌───────────────────────────────┴───────────────────────────────┐
                                                    ▼                                                               ▼
                                    ┌───────────────────────────────┐                             ┌──────────────────────────────────┐
                                    │   PostgreSQL 16 (with RLS)    │                             │ Private Encrypted Object Storage │
                                    │   SQLite dev/test fallback    │                             │  - Local Fernet AES-encrypted    │
                                    │   Alembic versioned schema    │                             │  - S3-compatible interface       │
                                    └───────────────────────────────┘                             └──────────────────────────────────┘
```

## 2. Backend Layers (`backend/app/`)

- **`core/config.py`**: Environment-driven settings via `pydantic-settings`. Enforces non-empty cryptographic keys outside `APP_ENV=development`.
- **`database/session.py`**: SQLAlchemy 2.0 engine, transaction context manager, SQLite FK enforcement, and PostgreSQL Row-Level Security (`app.current_user_id`, `app.current_user_role`) session variable propagation.
- **`models/`**: Normalised relational schema with UUID primary keys, foreign keys, composite indexes, and immutable version tables (`medical_record_versions`, `prescriptions` chained versions, append-only `audit_logs`).
- **`security/`**:
  - `crypto.py`: Argon2id hashing (`argon2-cffi`), Fernet symmetric encryption, HMAC-SHA256 record signatures and short-lived document download link signing.
  - `auth.py`: JWT issuance/validation, TOTP MFA (`pyotp`), sliding-window login rate limiter.
  - `permissions.py`: Centralised backend authorization guards (`require_roles`, `require_verified_doctor`, `assert_patient_access`, `assert_doctor_record_amendment_authority`).
- **`services/storage.py`**: Magic-byte signature checking (PDF/PNG/JPEG), MIME matching, heuristic active-content/malware scanning, and encrypted private object persistence.
- **`ai/engine.py`**: Traceable EHR summarization, Pandas/NumPy/scikit-learn trend analysis for explainable early risk indicators, age-appropriate bilingual preventive care, and safety-guarded educational assistant (`LLMProvider` interface with automatic rule-based fallback).

## 3. Frontend Layers (`frontend/src/`)

- **Role-Routed Portals**: `/patient/*`, `/doctor/*`, `/admin/*`, `/hospital/*` protected by `ProtectedRoute`.
- **Accessibility & Localisation (`contexts/AccessibilityContext.tsx`)**: English (`en`) and Tamil (`ta`) translation layer, Low-Bandwidth Mode (replaces heavy charts with lightweight tables and disables animations), Large Text mode, and High Contrast mode.

