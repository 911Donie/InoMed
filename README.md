# MediBridge — Unified Patient–Doctor Portal

MediBridge is a full-stack, security-first healthcare portal connecting **Patients**, **Verified Doctors**, **Hospitals**, and **System Administrators** around one unified, version-controlled Electronic Health Record (EHR). Doctors upload and edit records; patients get a read-only view. It adds medicine details, doctor-approved disease prevention guides, a chat assistant, symptom tracking that alerts the care team, Google Meet follow-ups, and English / Tamil / Hindi support.

> The project started as "UnifiedCare AI". Demo account emails still use the `unifiedcare.example` domain.

---

## Key Capabilities

- **Four Role-Isolated Portals**:
  - **Patient Portal**: Consolidated health timeline, doctor-signed prescriptions & version history, encrypted medical reports, appointment booking (including teleconsultation), medication/test/vaccine reminders, consent & access audit log, record correction requests, bilingual AI health assistant, and emergency contact access.
  - **Doctor Portal**: Credential-gated clinical workflow (unverified doctors are blocked at API level), authorised patient search, longitudinal vital comparison charts, signed medical records & prescriptions with immutable version amendments, explicit care delegation, clinician-verified report uploads, AI summary review, and preventive care approval.
  - **Hospital Portal**: Institution registration, department management, institutional doctor verification, appointment coordination, and consent-gated inpatient admission/discharge workflows.
  - **System Admin Portal**: Doctor verification approval queue, hospital approvals, account suspension, security event & audit monitoring, system configuration, and educational content management — **without unrestricted access to clinical records**.
- **Medical Record Integrity**: Every amendment creates a new version (`medical_record_versions` / chained `prescriptions`), preserving the original version and recording an append-only audit entry. Same-hospital doctors cannot modify another doctor's clinical notes or prescriptions without explicit delegation.
- **Cybersecurity Architecture**: Argon2id password hashing, TOTP MFA, session tracking & rotation, login rate limiting, magic-byte & heuristic malware upload checks, Fernet-encrypted private file storage, short-lived HMAC-signed download URLs, and PostgreSQL Row-Level Security.
- **AI Healthcare Intelligence (Non-Diagnostic)**:
  - Source-traceable EHR summaries with explicit data-gap reporting and doctor review sign-off.
  - Explainable Early Risk Indicators using Pandas, NumPy, and scikit-learn trend analysis against clinically reviewed reference ranges.
  - Bilingual (English & Tamil) RAG educational assistant with prompt-injection defence and immediate emergency symptom escalation.
- **Accessibility & Low-Resource Support**: Mobile-first UI, English + Tamil (`தமிழ்`) + Hindi (`हिन्दी`) localisation, Low-Bandwidth Mode (switches charts to lightweight tables & disables animations), Large Text mode, and High Contrast mode.

### MediBridge feature modules

| Module | Patient | Doctor |
|---|---|---|
| **Medicine details** (`/patient/medicines`) | Today's doses by time slot (morning/afternoon/evening/night), mark taken or skipped, 7-day adherence, purpose, food timing, side effects, precautions | Adds purpose, food timing, dose times, side effects and precautions when prescribing; sees the patient's adherence |
| **Disease prevention library** (`/patient/prevention`, `/doctor/prevention`) | Sees **only doctor-approved** guides (cold, flu, dengue, diabetes, hypertension, ...) in EN/TA/HI | Writes guides (start as *pending review*), approves, unpublishes or archives them |
| **Symptom tracker** (`/patient/symptoms`, `/doctor/symptoms`) | Logs symptom, severity 0–10, temperature, onset; gets instant rule-based advice | Gets a notification when a log is *attention* or worse; responds, or schedules a follow-up from the alert |
| **Chat assistant** (`/patient/assistant`) | Chat UI in EN/TA/HI; answers from approved guides and articles, answers "my medicines / next appointment / my allergies", escalates emergencies | — |
| **Follow-ups over Google Meet** (`/doctor/appointments`) | "Join Google Meet" button on video appointments | Suggested mode and urgency based on recent symptoms; Meet link created automatically or pasted by the doctor |
| **Notifications** | Bell with unread count, mark one or all as read | Same |
| **Printables** | Prescription print-out and an Emergency Health Card (blood group, allergies, conditions, medicines, emergency contact) | — |

**Symptom triage** (`backend/app/ai/triage.py`) is rule-based and explainable, not diagnostic. Red-flag phrases in English, Tamil or Hindi → *emergency*; severity ≥ 8 or temperature ≥ 40 °C → *urgent*; severity ≥ 5, temperature ≥ 38 °C, the same symptom on 3+ days in a week, or a 2-point worsening → *attention*. Anything at *attention* or above notifies the patient's care-team doctors. Notification text never includes clinical details.

**Google Meet setup.** Set `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` and `GOOGLE_REFRESH_TOKEN` (scope `calendar.events`) and video follow-ups get a Meet link through the Calendar API. The event title is generic and contains no patient data. Without these values the doctor pastes a `https://meet.google.com/xxx-xxxx-xxx` link; the server rejects anything else. `GET /api/v1/integrations/status` reports which mode is active.

---

## Project Structure

```
MediBridge/
├── backend/
│   ├── app/
│   │   ├── ai/            # Risk engine, traceable summariser, chat assistant, symptom triage
│   │   ├── api/           # FastAPI routers (auth, admin, ehr, documents, care, ai, features)
│   │   ├── core/          # Environment settings
│   │   ├── database/      # SQLAlchemy 2.0 session & PostgreSQL RLS context
│   │   ├── models/        # Normalised relational ORM models
│   │   ├── schemas/       # Pydantic v2 validation schemas
│   │   ├── security/      # Argon2id, JWT, TOTP MFA, RBAC & record authority guards
│   │   ├── services/      # Audit logging, encrypted storage, Google Meet, demo seeders
│   │   └── main.py        # FastAPI app + security headers middleware
│   ├── migrations/        # Alembic database migrations + Postgres RLS rules
│   ├── tests/             # Automated security, authorisation, document & AI tests
│   └── requirements.txt
├── frontend/              # React 18 + TypeScript + Vite + Tailwind + TanStack Query + Recharts
├── storage/private/       # Private encrypted local development storage
├── docs/                  # Architecture, security, database & API docs
├── docker-compose.yml     # PostgreSQL 16 + FastAPI backend + Vite frontend
└── .env.example           # Environment template (no hardcoded secrets)
```

---

## Quick Start (Local Development)

### 1. Environment Setup

```powershell
copy .env.example .env
```

### 2. Backend Setup & Migrations

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

API docs will be available at `http://localhost:8000/api/v1/docs`.

### 3. Frontend Setup

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`.

### 4. Docker Compose (PostgreSQL 16 + Backend + Frontend)

```powershell
docker compose up --build
```

---

## Synthetic Demo Accounts

All demo data is synthetic and explicitly labelled `DEMO`:

| Role | Email | Password |
|---|---|---|
| Patient (Primary Demo) | `patient.demo@unifiedcare.example` | `DemoPass#2026` |
| Patient 2 (Isolation Test) | `patient2.demo@unifiedcare.example` | `DemoPass#2026` |
| Verified Doctor | `doctor.verified@unifiedcare.example` | `DemoPass#2026` |
| Colleague Doctor (Same Hospital) | `doctor.colleague@unifiedcare.example` | `DemoPass#2026` |
| Unverified Doctor (Blocked) | `doctor.unverified@unifiedcare.example` | `DemoPass#2026` |
| Hospital Administrator | `hospital.demo@unifiedcare.example` | `DemoPass#2026` |
| System Administrator | `admin.demo@unifiedcare.example` | `DemoPass#2026` |

---

## Running Automated Tests

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

