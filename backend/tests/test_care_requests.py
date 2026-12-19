"""Choose-a-doctor flow, prescription pad header, dose ticking/un-ticking, consumption report, dynamic chatbot."""
from datetime import datetime, timedelta, timezone
import uuid

from tests.conftest import auth_headers

API = "/api/v1"
DOCTOR = "doctor.verified@unifiedcare.example"  # Internal & Preventive Medicine
CARDIO = "doctor.colleague@unifiedcare.example"  # Cardiology
PATIENT2 = "patient2.demo@unifiedcare.example"


def _new_patient(client) -> tuple[dict, str]:
    email = f"new.{uuid.uuid4().hex[:8]}@example.org"
    r = client.post(f"{API}/auth/register/patient", json={"email": email, "password": "NewPatient#2026", "full_name": "Asha Kumar"})
    assert r.status_code == 201, r.text
    headers = auth_headers(client, email, "NewPatient#2026")
    pid = client.get(f"{API}/patients/me/ehr", headers=headers).json()["patient"]["id"]
    return headers, pid


def _doctor_id(client, directory: list[dict], doc_headers: dict) -> str:
    name = client.get(f"{API}/auth/me", headers=doc_headers).json()["full_name"]
    return next(d["id"] for d in directory if d["full_name"] == name)


def _future(hours: int = 48) -> str:
    return (datetime.now(timezone.utc) + timedelta(hours=hours)).replace(minute=0, second=0, microsecond=0).isoformat()


def test_choose_doctor_accept_and_first_in_person_visit(client):
    pat, pid = _new_patient(client)
    doc = auth_headers(client, DOCTOR)
    cardio = auth_headers(client, CARDIO)

    # A new patient has no care team yet
    care = client.get(f"{API}/care/me", headers=pat).json()
    assert care["care_team"] == [] and care["requests"] == []

    # Ranking follows the consultation need
    directory = client.get(f"{API}/doctors/directory", headers=pat, params={"need": "chest pain and high blood pressure"}).json()
    assert directory["doctors"][0]["specialisation"] == "Cardiology"
    assert directory["doctors"][0]["is_match"] is True
    assert {"cardiology"} <= {a["area"] for a in directory["need_areas"]}

    doc_id = _doctor_id(client, directory["doctors"], doc)
    cardio_id = _doctor_id(client, directory["doctors"], cardio)

    # Patients cannot book with a doctor who has not accepted them
    blocked = client.post(
        f"{API}/appointments",
        headers=pat,
        json={"doctor_id": doc_id, "scheduled_start": _future(), "scheduled_end": _future(49), "appointment_type": "in_person", "reason": "Checkup"},
    )
    assert blocked.status_code == 403

    req = client.post(
        f"{API}/care-requests",
        headers=pat,
        json={
            "doctor_id": doc_id,
            "consultation_need": "Fever and body pain for 3 days",
            "preliminary_symptoms": "Fever 101F, tiredness",
            "date_of_birth": "1990-05-10",
            "biological_sex": "female",
        },
    )
    assert req.status_code == 201, req.text
    req_id = req.json()["id"]
    assert req.json()["status"] == "pending"

    # One pending request at a time
    again = client.post(f"{API}/care-requests", headers=pat, json={"doctor_id": cardio_id, "consultation_need": "Chest pain"})
    assert again.status_code == 409

    # Doctor gets a notification and sees the request with age and sex
    assert any(n["category"] == "care_request" for n in client.get(f"{API}/notifications", headers=doc).json())
    pending = client.get(f"{API}/doctors/me/care-requests", headers=doc, params={"status": "pending"}).json()
    mine = next(r for r in pending if r["id"] == req_id)
    assert mine["patient"]["biological_sex"] == "female"
    assert mine["patient"]["age"] >= 35
    assert mine["preliminary_symptoms"] == "Fever 101F, tiredness"

    # Before accepting, the doctor cannot open the patient's record
    assert client.get(f"{API}/patients/{pid}/ehr", headers=doc).status_code == 403
    # Another doctor cannot answer it
    assert client.post(f"{API}/care-requests/{req_id}/decline", headers=cardio, json={}).status_code == 404

    # Accepting needs a future, in-person first visit with a place
    past = client.post(
        f"{API}/care-requests/{req_id}/accept",
        headers=doc,
        json={"scheduled_start": (datetime.now(timezone.utc) - timedelta(days=1)).isoformat(), "visit_location": "Room 4, OPD"},
    )
    assert past.status_code == 400
    no_place = client.post(f"{API}/care-requests/{req_id}/accept", headers=doc, json={"scheduled_start": _future(500)})
    assert no_place.status_code == 422

    ok = client.post(
        f"{API}/care-requests/{req_id}/accept",
        headers=doc,
        json={"scheduled_start": _future(501), "duration_minutes": 30, "visit_location": "Room 4, OPD block", "visit_instructions": "Bring old reports"},
    )
    assert ok.status_code == 200, ok.text
    body = ok.json()
    assert body["status"] == "accepted"
    assert body["first_appointment"]["appointment_type"] == "in_person"
    assert body["visit_location"] == "Room 4, OPD block"

    # Answered requests are final
    assert client.post(f"{API}/care-requests/{req_id}/decline", headers=doc, json={}).status_code == 409

    # The patient now has a doctor and an in-person appointment; the doctor has the patient
    care = client.get(f"{API}/care/me", headers=pat).json()
    assert [d["id"] for d in care["care_team"]] == [doc_id]
    appts = client.get(f"{API}/appointments", headers=pat).json()
    assert any(a["appointment_type"] == "in_person" and a["doctor_id"] == doc_id for a in appts)
    assert any(p["id"] == pid for p in client.get(f"{API}/doctors/me/patients", headers=doc).json())
    assert client.get(f"{API}/patients/{pid}/ehr", headers=doc).status_code == 200

    # Prescription pad header: name, sex, age, preliminary symptoms; doctor adds observed symptoms
    intake = client.get(f"{API}/patients/{pid}/intake", headers=doc).json()
    assert intake["full_name"] == "Asha Kumar" and intake["biological_sex"] == "female" and intake["age"] >= 35
    assert intake["preliminary_symptoms"] == "Fever 101F, tiredness"
    assert intake["first_visit"]["location"] == "Room 4, OPD block"
    put = client.put(f"{API}/patients/{pid}/intake", headers=doc, json={"observed_symptoms": "Temp 38.6C, mild dehydration"})
    assert put.status_code == 200
    assert client.get(f"{API}/patients/{pid}/intake", headers=doc).json()["observed_symptoms"] == "Temp 38.6C, mild dehydration"
    # Other patients and other doctors cannot read it
    assert client.get(f"{API}/patients/{pid}/intake", headers=auth_headers(client, PATIENT2)).status_code == 403
    assert client.put(f"{API}/patients/{pid}/intake", headers=cardio, json={"observed_symptoms": "x"}).status_code == 403

    # Patients now ask for further visits through appointment requests (tests/test_scheduling.py)
    booked = client.post(
        f"{API}/appointments",
        headers=pat,
        json={"doctor_id": doc_id, "scheduled_start": _future(520), "scheduled_end": _future(521), "appointment_type": "in_person", "reason": "Review"},
    )
    assert booked.status_code == 403


def test_decline_and_cancel(client):
    pat, _ = _new_patient(client)
    cardio = auth_headers(client, CARDIO)
    directory = client.get(f"{API}/doctors/directory", headers=pat).json()["doctors"]
    cardio_id = _doctor_id(client, directory, cardio)

    r1 = client.post(f"{API}/care-requests", headers=pat, json={"doctor_id": cardio_id, "consultation_need": "Palpitations"}).json()
    assert client.post(f"{API}/care-requests/{r1['id']}/cancel", headers=pat).json()["status"] == "cancelled"

    r2 = client.post(f"{API}/care-requests", headers=pat, json={"doctor_id": cardio_id, "consultation_need": "Palpitations"}).json()
    declined = client.post(f"{API}/care-requests/{r2['id']}/decline", headers=cardio, json={"reason": "Not taking new patients this month"})
    assert declined.status_code == 200 and declined.json()["status"] == "declined"
    care = client.get(f"{API}/care/me", headers=pat).json()
    assert care["care_team"] == [] and not care["has_pending_request"]
    assert care["requests"][0]["doctor_response"] == "Not taking new patients this month"
    status_in_dir = next(d for d in client.get(f"{API}/doctors/directory", headers=pat).json()["doctors"] if d["id"] == cardio_id)
    assert status_in_dir["my_request_status"] == "declined"


def test_dose_checkboxes_report_and_edit_keeps_ticks(client):
    pat, pid = _new_patient(client)
    doc = auth_headers(client, DOCTOR)
    directory = client.get(f"{API}/doctors/directory", headers=pat).json()["doctors"]
    doc_id = _doctor_id(client, directory, doc)
    req = client.post(f"{API}/care-requests", headers=pat, json={"doctor_id": doc_id, "consultation_need": "Fever"}).json()
    client.post(f"{API}/care-requests/{req['id']}/accept", headers=doc, json={"scheduled_start": _future(540), "visit_location": "OPD"})

    rx = client.post(
        f"{API}/prescriptions",
        headers=doc,
        json={
            "patient_id": pid,
            "diagnosis_reference": "Viral fever",
            "items": [{"medication_name": "Dolo 650", "dosage": "650 mg", "frequency": "Thrice daily", "duration_days": 3,
                       "food_timing": "after_food", "timing_slots": ["morning", "afternoon", "night"]}],
        },
    )
    assert rx.status_code == 201, rx.text
    today = datetime.now(timezone.utc).date().isoformat()
    sched = client.get(f"{API}/medications/schedule", headers=pat, params={"on": today}).json()
    item = sched["items"][0]
    assert [s["slot"] for s in item["slots"]] == ["morning", "afternoon", "night"]

    for slot in ("morning", "afternoon"):
        assert client.post(f"{API}/medications/doses", headers=pat, json={"prescription_item_id": item["prescription_item_id"], "slot": slot, "status": "taken", "dose_date": today}).status_code == 201
    # Un-tick the afternoon box
    assert client.post(f"{API}/medications/doses", headers=pat, json={"prescription_item_id": item["prescription_item_id"], "slot": "afternoon", "status": "pending", "dose_date": today}).status_code == 201
    slots = client.get(f"{API}/medications/schedule", headers=pat, params={"on": today}).json()["items"][0]["slots"]
    assert [s["status"] for s in slots] == ["taken", "pending", "pending"]

    # Doctor sees the day-by-day consumption report
    report = client.get(f"{API}/patients/{pid}/consumption-report", headers=doc, params={"days": 7}).json()
    assert report["patient_name"] == "Asha Kumar"
    today_row = report["daily"][0]
    assert today_row["is_today"] and today_row["expected"] == 3 and today_row["taken"] == 1
    assert {d["status"] for d in today_row["doses"]} == {"taken", "pending"}
    assert report["medicines"][0]["medication_name"] == "Dolo 650"
    # Other patients cannot read it
    assert client.get(f"{API}/patients/{pid}/consumption-report", headers=auth_headers(client, PATIENT2)).status_code == 403

    # Doctor edits the prescription: the morning tick survives on the new version
    amended = client.post(
        f"{API}/prescriptions/{rx.json()['id']}/amend",
        headers=doc,
        json={
            "amendment_reason": "Add evening dose instead of afternoon",
            "diagnosis_reference": "Viral fever",
            "instructions": "",
            "items": [{"medication_name": "Dolo 650", "dosage": "650 mg", "frequency": "Thrice daily", "duration_days": 3,
                       "food_timing": "after_food", "timing_slots": ["morning", "evening", "night"]}],
        },
    )
    assert amended.status_code == 201, amended.text
    new_slots = client.get(f"{API}/medications/schedule", headers=pat, params={"on": today}).json()["items"][0]["slots"]
    assert [(s["slot"], s["status"]) for s in new_slots] == [("morning", "taken"), ("evening", "pending"), ("night", "pending")]


def test_dynamic_chatbot(client):
    pat, pid = _new_patient(client)

    hi = client.post(f"{API}/ai/assistant", headers=pat, json={"question": "hello", "language": "en"}).json()
    assert hi["intent"] == "greeting" and "Asha" in hi["reply"]
    assert hi["follow_up_suggestions"]

    who = client.post(f"{API}/ai/assistant", headers=pat, json={"question": "who is my doctor?", "language": "en"}).json()
    assert who["intent"] == "my_doctor" and "Find a Doctor" in who["reply"]

    doc = auth_headers(client, DOCTOR)
    directory = client.get(f"{API}/doctors/directory", headers=pat).json()["doctors"]
    doc_id = _doctor_id(client, directory, doc)
    req = client.post(f"{API}/care-requests", headers=pat, json={"doctor_id": doc_id, "consultation_need": "Fever"}).json()
    client.post(f"{API}/care-requests/{req['id']}/accept", headers=doc, json={"scheduled_start": _future(560), "visit_location": "OPD"})
    client.post(
        f"{API}/prescriptions",
        headers=doc,
        json={"patient_id": pid, "items": [{"medication_name": "Dolo 650", "dosage": "650 mg", "frequency": "Thrice daily", "duration_days": 3,
                                             "purpose": "Fever and pain", "side_effects": "Rarely nausea", "timing_slots": ["morning", "afternoon", "night"]}]},
    )

    med = client.post(f"{API}/ai/assistant", headers=pat, json={"question": "tell me about dolo", "language": "en"}).json()
    assert med["intent"] == "medicine_detail" and "Fever and pain" in med["reply"]

    follow = client.post(
        f"{API}/ai/assistant",
        headers=pat,
        json={"question": "what are its side effects?", "language": "en",
              "history": [{"role": "user", "text": "tell me about dolo"}, {"role": "bot", "text": med["reply"]}]},
    ).json()
    assert follow["intent"] == "medicine_detail" and "Rarely nausea" in follow["reply"]

    now = client.post(f"{API}/ai/assistant", headers=pat, json={"question": "what medicine should I take now?", "language": "ta"}).json()
    assert now["intent"] == "doses_today" and "Dolo 650" in now["reply"]

    # Safety layers still come first
    em = client.post(f"{API}/ai/assistant", headers=pat, json={"question": "I have chest pain", "language": "en"}).json()
    assert em["emergency_escalated"] is True


def test_chat_suggestions_hit_their_intents_in_every_language(client):
    """The starter and follow-up chips the UI shows must land on the intended answer, not the generic fallback."""
    pat, _ = _new_patient(client)
    cases = {
        "doses_today": ["What medicine should I take now?", "இப்போது என்ன மருந்து எடுக்க வேண்டும்?", "अभी कौन सी दवा लेनी है?"],
        "adherence": ["How consistent have I been?", "நான் எவ்வளவு சீராக மருந்து எடுத்தேன்?", "मैं दवा कितनी नियमित ले रहा हूँ?"],
        "my_doctor": ["Who is my doctor?", "என் மருத்துவர் யார்?", "मेरे डॉक्टर कौन हैं?"],
        "next_appointment": ["When is my next appointment?", "என் அடுத்த நியமனம் எப்போது?", "मेरा अगला अपॉइंटमेंट कब है?"],
        "choose_doctor": ["How do I choose a doctor?", "மருத்துவரை எப்படித் தேர்வு செய்வது?", "डॉक्टर कैसे चुनूँ?"],
    }
    for intent, questions in cases.items():
        for lang, q in zip(("en", "ta", "hi"), questions):
            r = client.post(f"{API}/ai/assistant", headers=pat, json={"question": q, "language": lang}).json()
            assert r["intent"] == intent, (lang, q, r["intent"])
