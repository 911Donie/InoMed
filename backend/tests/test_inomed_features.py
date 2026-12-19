"""Tests for MediBridge modules: symptom tracker, prevention library, medicine schedule, follow-ups, multilingual chatbot."""
from datetime import datetime, timedelta, timezone
import uuid

from app.api.features import derive_slots
from tests.conftest import auth_headers

API = "/api/v1"
PATIENT = "patient.demo@unifiedcare.example"
PATIENT2 = "patient2.demo@unifiedcare.example"
DOCTOR = "doctor.verified@unifiedcare.example"
COLLEAGUE = "doctor.colleague@unifiedcare.example"
UNVERIFIED = "doctor.unverified@unifiedcare.example"


def _patient_id(client, headers):
    return client.get(f"{API}/patients/me/ehr", headers=headers).json()["patient"]["id"]


# ---------------- Symptom tracker ----------------


def test_symptom_triage_levels_and_doctor_alerting(client):
    pat = auth_headers(client, PATIENT)
    doc = auth_headers(client, DOCTOR)

    mild = client.post(f"{API}/symptoms", headers=pat, json={"symptom": "Runny nose", "severity": 2})
    assert mild.status_code == 201
    assert mild.json()["triage_level"] == "routine"
    assert mild.json()["doctors_notified"] == 0
    assert mild.json()["status"] == "resolved"
    assert set(mild.json()["advice"]) == {"en", "ta", "hi"}

    fever = client.post(
        f"{API}/symptoms", headers=pat, json={"symptom": "Fever", "severity": 8, "temperature_c": 39.2, "notes": "Body ache"}
    )
    assert fever.status_code == 201
    body = fever.json()
    assert body["triage_level"] == "urgent"
    assert body["doctors_notified"] >= 1
    assert any("Severity" in r for r in body["triage_reasons"])

    emergency = client.post(f"{API}/symptoms", headers=pat, json={"symptom": "Chest pain", "severity": 6})
    assert emergency.json()["triage_level"] == "emergency"

    # Doctor in the care team sees the alerts, most serious first
    alerts = client.get(f"{API}/doctors/me/symptom-alerts", headers=doc)
    assert alerts.status_code == 200
    levels = [a["triage_level"] for a in alerts.json()]
    assert levels[0] == "emergency"
    assert "urgent" in levels
    assert all(a["patient_name"] for a in alerts.json())

    # Doctor received a privacy-safe notification (no symptom text in it)
    notes = client.get(f"{API}/notifications", headers=doc).json()
    sym_notes = [n for n in notes if n["category"] == "symptom_alert"]
    assert sym_notes
    assert all("Fever" not in n["message_preview"] and "Chest" not in n["message_preview"] for n in sym_notes)

    # Doctor responds; patient sees the response
    review = client.post(
        f"{API}/symptoms/{body['id']}/review",
        headers=doc,
        json={"status": "acknowledged", "doctor_response": "Please take paracetamol and come in tomorrow."},
    )
    assert review.status_code == 200
    mine = client.get(f"{API}/symptoms/me", headers=pat).json()
    reviewed = next(s for s in mine if s["id"] == body["id"])
    assert reviewed["status"] == "acknowledged"
    assert reviewed["reviewed_by"]


def test_worsening_symptom_escalates(client):
    pat = auth_headers(client, PATIENT)
    client.post(f"{API}/symptoms", headers=pat, json={"symptom": "Back pain", "severity": 2})
    worse = client.post(f"{API}/symptoms", headers=pat, json={"symptom": "back  PAIN", "severity": 5})
    assert worse.json()["triage_level"] in ("attention", "urgent")
    assert any("worse" in r.lower() for r in worse.json()["triage_reasons"])


def test_symptom_isolation(client):
    pat = auth_headers(client, PATIENT)
    pat_id = _patient_id(client, pat)
    entry = client.post(f"{API}/symptoms", headers=pat, json={"symptom": "Cough", "severity": 6}).json()

    pat2 = auth_headers(client, PATIENT2)
    assert client.get(f"{API}/patients/{pat_id}/symptoms", headers=pat2).status_code == 403

    colleague = auth_headers(client, COLLEAGUE)
    assert client.get(f"{API}/patients/{pat_id}/symptoms", headers=colleague).status_code == 403
    assert all(a["patient_id"] != pat_id for a in client.get(f"{API}/doctors/me/symptom-alerts", headers=colleague).json())
    denied = client.post(
        f"{API}/symptoms/{entry['id']}/review", headers=colleague, json={"status": "resolved", "doctor_response": "ok"}
    )
    assert denied.status_code == 403

    # Doctors cannot log symptoms on behalf of patients via this endpoint
    doc = auth_headers(client, DOCTOR)
    assert client.post(f"{API}/symptoms", headers=doc, json={"symptom": "x" * 3, "severity": 1}).status_code == 403


# ---------------- Prevention library ----------------


def test_prevention_guides_require_doctor_approval(client):
    pat = auth_headers(client, PATIENT)
    doc = auth_headers(client, DOCTOR)

    visible = {g["slug"] for g in client.get(f"{API}/prevention-guides", headers=pat).json()}
    assert "common-cold" in visible
    assert "typhoid" not in visible  # seeded as pending review

    # Patients cannot see drafts even if they ask
    asked = {g["slug"] for g in client.get(f"{API}/prevention-guides?include_unapproved=true", headers=pat).json()}
    assert "typhoid" not in asked

    all_for_doc = client.get(f"{API}/prevention-guides?include_unapproved=true", headers=doc).json()
    typhoid = next(g for g in all_for_doc if g["slug"] == "typhoid")
    assert typhoid["status"] == "pending_review"

    # Unverified doctors and patients cannot approve
    unverified = auth_headers(client, UNVERIFIED)
    assert client.post(f"{API}/prevention-guides/{typhoid['id']}/review", headers=unverified, json={"decision": "approved"}).status_code == 403
    assert client.post(f"{API}/prevention-guides/{typhoid['id']}/review", headers=pat, json={"decision": "approved"}).status_code == 403

    ok = client.post(f"{API}/prevention-guides/{typhoid['id']}/review", headers=doc, json={"decision": "approved"})
    assert ok.status_code == 200
    assert ok.json()["approved_by_name"]
    visible = {g["slug"] for g in client.get(f"{API}/prevention-guides", headers=pat).json()}
    assert "typhoid" in visible

    # Search works across languages
    hindi = client.get(f"{API}/prevention-guides", headers=pat, params={"q": "डेंगू"}).json()
    assert [g["slug"] for g in hindi] == ["dengue"]


def test_doctor_can_author_guide_which_starts_pending(client):
    doc = auth_headers(client, DOCTOR)
    pat = auth_headers(client, PATIENT)
    created = client.post(
        f"{API}/prevention-guides",
        headers=doc,
        json={
            "slug": "conjunctivitis",
            "category": "infectious",
            "disease_name": {"en": "Conjunctivitis (Pink Eye)", "hi": "आँख आना"},
            "summary": {"en": "Eye infection that spreads by touch."},
            "prevention_steps": {"en": ["Do not share towels or eye drops.", "Wash hands before touching eyes."]},
            "keywords": ["pink eye", "eye flu"],
            "source_citation": "NHM eye-flu advisory",
        },
    )
    assert created.status_code == 201
    assert created.json()["status"] == "pending_review"
    assert "conjunctivitis" not in {g["slug"] for g in client.get(f"{API}/prevention-guides", headers=pat).json()}
    assert client.post(f"{API}/prevention-guides", headers=pat, json=created.json() | {"slug": "x-y-z"}).status_code in (403, 422)


# ---------------- Medicines & adherence ----------------


def test_frequency_to_slots():
    assert derive_slots("Once daily (Morning)", None) == ["morning"]
    assert derive_slots("Twice daily", None) == ["morning", "night"]
    assert derive_slots("1-0-1", None) == ["morning", "night"]
    assert derive_slots("TDS after food", None) == ["morning", "afternoon", "night"]
    assert derive_slots("At bedtime", None) == ["night"]
    assert derive_slots("anything", ["night", "morning"]) == ["morning", "night"]


def test_medicine_schedule_dose_logging_and_adherence(client):
    pat = auth_headers(client, PATIENT)
    doc = auth_headers(client, DOCTOR)
    pat_id = _patient_id(client, pat)

    sched = client.get(f"{API}/medications/schedule", headers=pat)
    assert sched.status_code == 200
    amlo = next(i for i in sched.json()["items"] if i["medication_name"].startswith("Amlodipine"))
    assert amlo["purpose"] and amlo["food_timing"] == "after_food"
    assert [s["slot"] for s in amlo["slots"]] == ["morning"]

    bad = client.post(f"{API}/medications/doses", headers=pat, json={"prescription_item_id": amlo["prescription_item_id"], "slot": "night", "status": "taken"})
    assert bad.status_code == 400
    future = client.post(
        f"{API}/medications/doses",
        headers=pat,
        json={"prescription_item_id": amlo["prescription_item_id"], "slot": "morning", "status": "taken", "dose_date": (datetime.now(timezone.utc).date() + timedelta(days=2)).isoformat()},
    )
    assert future.status_code == 400

    ok = client.post(f"{API}/medications/doses", headers=pat, json={"prescription_item_id": amlo["prescription_item_id"], "slot": "morning", "status": "taken"})
    assert ok.status_code == 201
    again = client.get(f"{API}/medications/schedule", headers=pat).json()
    assert next(i for i in again["items"] if i["prescription_item_id"] == amlo["prescription_item_id"])["slots"][0]["status"] == "taken"

    adherence = client.get(f"{API}/patients/{pat_id}/adherence", headers=doc)
    assert adherence.status_code == 200
    assert adherence.json()["overall_percent"] is not None and adherence.json()["overall_percent"] > 0

    pat2 = auth_headers(client, PATIENT2)
    assert client.get(f"{API}/patients/{pat_id}/adherence", headers=pat2).status_code == 403


def test_prescription_items_accept_medicine_details(client):
    doc = auth_headers(client, DOCTOR)
    pat = auth_headers(client, PATIENT)
    pat_id = _patient_id(client, pat)
    rx = client.post(
        f"{API}/prescriptions",
        headers=doc,
        json={
            "patient_id": pat_id,
            "diagnosis_reference": "Acute pharyngitis",
            "items": [{
                "medication_name": "Paracetamol",
                "dosage": "500 mg",
                "frequency": "As needed",
                "duration_days": 3,
                "purpose": "Fever and throat pain relief",
                "food_timing": "after_food",
                "timing_slots": ["night", "morning", "afternoon"],
                "side_effects": "Rare at normal doses",
                "precautions": "Max 4 tablets in 24 hours",
            }],
        },
    )
    assert rx.status_code == 201, rx.text
    item = rx.json()["items"][0]
    assert item["timing_slots"] == ["morning", "afternoon", "night"]
    assert item["purpose"] == "Fever and throat pain relief"

    bad = client.post(
        f"{API}/prescriptions",
        headers=doc,
        json={"patient_id": pat_id, "items": [{"medication_name": "X-med", "dosage": "1", "frequency": "od", "duration_days": 1, "timing_slots": ["midnight"]}]},
    )
    assert bad.status_code == 422


# ---------------- Follow-ups & Google Meet ----------------


def test_follow_up_scheduling_with_meet_links(client):
    doc = auth_headers(client, DOCTOR)
    pat = auth_headers(client, PATIENT)
    pat_id = _patient_id(client, pat)
    start = (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()
    later = (datetime.now(timezone.utc) + timedelta(days=2, hours=1)).isoformat()  # a doctor cannot double-book a slot

    sugg = client.get(f"{API}/follow-ups/suggestion", headers=doc, params={"patient_id": pat_id})
    assert sugg.status_code == 200
    assert sugg.json()["suggested_mode"] in ("in_person", "teleconsultation")
    assert sugg.json()["rationale"]

    # A suggestion opened from a specific alert is based on that alert's symptom
    alerts = client.get(f"{API}/doctors/me/symptom-alerts", headers=doc, params={"include_closed": True}).json()
    chosen = next(a for a in alerts if a["patient_id"] == pat_id)
    pinned = client.get(
        f"{API}/follow-ups/suggestion", headers=doc, params={"patient_id": pat_id, "symptom_log_id": chosen["id"]}
    )
    assert pinned.status_code == 200
    assert pinned.json()["based_on_symptom"]["id"] == chosen["id"]
    missing = client.get(
        f"{API}/follow-ups/suggestion", headers=doc, params={"patient_id": pat_id, "symptom_log_id": str(uuid.uuid4())}
    )
    assert missing.status_code == 404

    bad = client.post(
        f"{API}/follow-ups",
        headers=doc,
        json={"patient_id": pat_id, "scheduled_start": start, "mode": "teleconsultation", "reason": "BP review", "meet_link": "https://evil.example/meet"},
    )
    assert bad.status_code == 400

    good = client.post(
        f"{API}/follow-ups",
        headers=doc,
        json={"patient_id": pat_id, "scheduled_start": start, "mode": "teleconsultation", "priority": "soon", "reason": "BP review", "meet_link": "https://meet.google.com/abc-defg-hij"},
    )
    assert good.status_code == 201
    assert good.json()["meeting_provider"] == "google_meet_manual"
    assert good.json()["teleconsultation_link"] == "https://meet.google.com/abc-defg-hij"

    pending = client.post(
        f"{API}/follow-ups",
        headers=doc,
        json={"patient_id": pat_id, "scheduled_start": later, "mode": "teleconsultation", "reason": "Lab review"},
    )
    assert pending.json()["meeting_link_pending"] is True
    appt_id = pending.json()["id"]

    # Patient cannot set the link; doctor can, and only a genuine Meet URL
    assert client.patch(f"{API}/appointments/{appt_id}", headers=pat, json={"teleconsultation_link": "https://meet.google.com/abc-defg-hij"}).status_code == 403
    assert client.patch(f"{API}/appointments/{appt_id}", headers=doc, json={"teleconsultation_link": "javascript:alert(1)"}).status_code == 400
    assert client.patch(f"{API}/appointments/{appt_id}", headers=doc, json={"teleconsultation_link": "https://meet.google.com/xyz-abcd-efg"}).status_code == 200

    listed = client.get(f"{API}/appointments", headers=pat).json()
    appt = next(a for a in listed if a["id"] == appt_id)
    assert appt["teleconsultation_link"] == "https://meet.google.com/xyz-abcd-efg"
    assert appt["is_follow_up"] is True
    # Times come back with a UTC offset (SQLite drops tzinfo; browsers would read naive strings as local time)
    returned = datetime.fromisoformat(appt["scheduled_start"])
    assert returned.tzinfo is not None
    assert returned == datetime.fromisoformat(later)

    # Colleague without a care relationship cannot schedule for this patient
    colleague = auth_headers(client, COLLEAGUE)
    assert client.post(
        f"{API}/follow-ups", headers=colleague, json={"patient_id": pat_id, "scheduled_start": start, "mode": "in_person", "reason": "x-ray"}
    ).status_code == 403


# ---------------- Multilingual chatbot ----------------


def test_chatbot_prevention_hindi_and_personal_intents(client):
    pat = auth_headers(client, PATIENT)

    hi = client.post(f"{API}/ai/assistant", headers=pat, json={"question": "डेंगू से कैसे बचें?", "language": "hi"})
    assert hi.status_code == 200
    assert "बचाव" in hi.json()["reply"]
    assert hi.json()["sources"]

    en = client.post(f"{API}/ai/assistant", headers=pat, json={"question": "How do I prevent a common cold?", "language": "en"})
    assert "doctor-approved" in en.json()["sources"][0]["title"]
    assert any(a["route"] == "/patient/prevention" for a in en.json()["suggested_actions"])

    meds = client.post(f"{API}/ai/assistant", headers=pat, json={"question": "What are my current medicines?", "language": "en"})
    assert meds.json()["intent"] == "my_medicines"
    assert "Amlodipine" in meds.json()["reply"]

    appt = client.post(f"{API}/ai/assistant", headers=pat, json={"question": "When is my next appointment?", "language": "ta"})
    assert appt.json()["intent"] == "next_appointment"

    emerg = client.post(f"{API}/ai/assistant", headers=pat, json={"question": "मुझे सीने में दर्द है", "language": "hi"})
    assert emerg.json()["emergency_escalated"] is True

    assert client.post(f"{API}/ai/assistant", headers=pat, json={"question": "hello", "language": "fr"}).status_code == 422


def test_notifications_mark_all_read(client):
    doc = auth_headers(client, DOCTOR)
    res = client.post(f"{API}/notifications/read-all", headers=doc)
    assert res.status_code == 200
    assert all(n["is_read"] for n in client.get(f"{API}/notifications", headers=doc).json())
