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

## The Care Loop

**The doctor explained it. Did the patient understand it?** These modules look after the time between two visits. For a walkthrough and answers to likely questions, see [docs/DEMO.md](docs/DEMO.md).

| Step | Patient | Doctor |
|---|---|---|
| **Rehearse** (`/patient/my-day`, `/doctor/prescriptions`) | Describes an ordinary day: sleep, meals, work, tea, fasts | Sees how many doses of the draft fit that day, what gets in the way, and whether another time fits better. Can practise the explanation with a simulated patient |
| **Understand** (`/patient/say-it-back`) | Says in their own words how they take a medicine. The app highlights what it understood, compares it with the signed prescription, explains only what was wrong and asks again | Sees what the patient said next to what the prescription says, and can ask for a repeat |
| **Stay safe** (`/patient/remedies`, `/doctor/prescriptions`) | Tells the app about kashayam, juices and supplements; learns whether one clashes with a medicine | Allergy, duplicate, medicine and home-remedy checks while typing a prescription. Overriding an allergy needs a reason, which is audited |
| **Notice** (`/patient/symptoms`) | Says how they feel. The words become a structured report that the patient confirms. Can also check whether a strip is the prescribed medicine (`/patient/strip-check`) | Sees when a symptom began after a medicine known to cause it, with the Naranjo scale started |
| **Act** (`/doctor`) | Gets the reply and the follow-up | Care Pulse: one ordered list of patients, with every reason shown |
| **Protect the district** (`/doctor/radar`) | Gets approved prevention steps when illness rises nearby | Compares the last 7 days with the 4 weeks before, per district. Counts under 5 are hidden |

How it works, in `backend/app/care/`:

- `language.py` reads Tamil, Hindi and English, including Tamil and Hindi typed in English letters, with written patterns. These make no model call, so the app runs without an AI key. An AI engine can add what the patterns missed (see [AI engine](#ai-engine)).
- `teachback.py` builds questions and explanations from the prescription itself. After two wrong answers on a topic, the doctor is told.
- `remedies.py` holds the interaction rules. Each has a severity, an evidence grade and a source.
- `side_effects.py` links symptoms to medicines by timing and listed effects. It fills in only the Naranjo answers the record supports.
- `rehearsal.py` places each dose on each day of the course and checks it against sleep, meals, work, tea, weekly fasts and Ramadan. It suggests another time only for medicines where the rules allow it, never for medicines that can drop blood sugar.
- `explain.py` checks what the doctor says in practice against the draft, and gives the simulated patient's answer when no AI engine is on.
- `strip.py` compares a strip with the prescription. It says "this is it" only after comparing the strength too.
- `pulse.py` adds up points for the doctor's list. This is a heuristic, not a validated score.
- `radar.py` raises a district when the week exceeds both the mean plus three standard deviations and 1.5 times the mean.

**Was the rehearsal right?** `/doctor/rehearsal` repeats the last 14 days and sets them against the doses patients ticked off. The demo numbers are invented, so they show the method and prove nothing.

**Limits.** MediBridge does not diagnose and never tells a patient to stop a prescribed medicine. It has not been tested in a clinic. The remedy list is short and needs review by a pharmacist. District counts in the demo are synthetic. Speech is turned into text by the browser, which may use its own online service; MediBridge receives only the text.

### AI engine

An administrator chooses the engine under **Admin > AI engine** (`/admin/ai`): built-in rules, Anthropic Claude, OpenAI or Google Gemini. Built-in rules are the default and need no key.

1. Open **Key and model** for a provider, paste an API key and press **Save and test**. The test makes one small paid request.
2. Press **Use this engine**. This is possible only after a successful test.
3. Switch off any use you do not want, and set the daily limit.

Keys can also be set on the server as `ANTHROPIC_API_KEY`, `OPENAI_API_KEY` or `GEMINI_API_KEY`. A saved key is encrypted with `STORAGE_ENCRYPTION_KEY` and is never sent back to the browser.

| Use | What the engine does | What the rules still decide |
|---|---|---|
| Simulated patient | Answers the doctor who practises an explanation | Which points were clear, missing or wrong |
| Listening | Finds meaning the patterns missed in say-it-back, check-ins and My day | Whether the answer is right, and the triage level |
| Strip photos | Reads the label | Whether the strip matches, has expired or clashes with an allergy |
| Health assistant | Writes an answer from approved guides, articles and the built-in health notes. It gets the question, not the patient's record | Emergencies, answers about the patient's own record, and which sources it may use |
| Report summary | Writes the summary in AI & Report Review | Which values are abnormal and which conditions to look at. A summary with a number that is not in the record is dropped |

- A patient's information is sent only if the patient agreed on the consent page. Names, phone numbers, emails and record numbers are removed from text first. Photos cannot be cleaned this way, so the app asks patients to keep names and faces out of the picture.
- In say-it-back and check-ins, the engine must quote the patient's exact words. Anything it cannot quote is dropped.
- If the engine is off, slow, over its limit or wrong, the built-in rules answer.
- With Claude, a request the model declines may be answered by another Claude model (the `fallbacks` setting in `backend/app/ai/providers.py`).
- Usage logs hold counts, tokens and time, never questions or answers.
- What each provider does with the data depends on your agreement with it. Check this before using real patient data.

### Evidence

- WHO, [about half of patients in developed countries take long-term medicine as prescribed](https://www.who.int/news/item/01-07-2003-failure-to-take-prescribed-medicine-for-chronic-diseases-is-a-massive-world-wide-problem)
- [TIME trial](https://pubmed.ncbi.nlm.nih.gov/36240838/): blood pressure tablets in the evening or the morning gave similar outcomes
- Kessels 2003, [Patients' memory for medical information](https://pmc.ncbi.nlm.nih.gov/articles/PMC539473): 40–80% is forgotten immediately
- [Review of teach-back](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC8508113/) and [a second review](https://pmc.ncbi.nlm.nih.gov/articles/PMC6590951); study quality varies
- [Telling a physician about complementary medicine](https://www.frontiersin.org/articles/10.3389/fmed.2025.1657005/full): 23–37% worldwide
- [Naranjo scale](https://ncbi.nlm.nih.gov/books/NBK548069/bin/Naranjoassessment.pdf)
- Sources for each remedy and medicine rule are linked in the app and in `remedies.py`

---

## Project Structure

```
MediBridge/
├── backend/
│   ├── app/
│   │   ├── ai/            # AI engines and safeguards, risk engine, summariser, chat assistant, symptom triage
│   │   ├── api/           # FastAPI routers (auth, admin, ehr, documents, care, ai, ai_engine, features, care_loop, rehearsal)
│   │   ├── care/          # Care Loop engines: language, rehearsal, teach-back, remedies, side effects, pulse, radar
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

The app starts empty. To add the synthetic demo accounts and data below, run this once in the `backend` folder:

```powershell
python -m app.seed
```

API docs will be available at `http://localhost:8000/api/v1/docs`.

### 3. Frontend Setup

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. The landing page has one-click demo sign-in.

Demo data is dated relative to the day it is created. For a fresh demo, stop the backend, delete `backend/unifiedcare_dev.db` and start it again. This erases everything in the local database.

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
| Care Pulse patients | `lakshmi.demo`, `joseph.demo`, `farida.demo`, `ravi.demo` (same domain) | `DemoPass#2026` |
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

