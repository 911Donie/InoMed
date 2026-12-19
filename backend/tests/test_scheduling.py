"""Working hours in 30-minute slots, the doctor's day schedule, follow-up and reschedule requests."""
from datetime import date, datetime, time, timedelta, timezone

from tests.conftest import auth_headers
from tests.test_care_requests import API, CARDIO, _doctor_id, _new_patient

HOURS = ["09:00-12:00", "13:00-17:00"]


def _at(day: date, hh: int, mm: int = 0) -> str:
    return datetime.combine(day, time(hh, mm), tzinfo=timezone.utc).isoformat()


def _day(cal: dict, day: date) -> dict:
    return next(d for d in cal["days"] if d["date"] == day.isoformat())


def _slot(day_row: dict, label: str) -> dict:
    return next(s for s in day_row["slots"] if s["time_label"].startswith(label))


def test_working_hours_requests_and_reschedule(client):
    doc = auth_headers(client, CARDIO)

    # Working hours are kept as 30-minute slots; odd edges snap to the half hour
    saved = client.put(
        f"{API}/doctors/me/availability",
        headers=doc,
        json={"availability_schedule": {d: [*HOURS, "18:10-19:00"] for d in ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")}, "teleconsultation_enabled": True},
    )
    assert saved.status_code == 200
    assert saved.json()["availability_schedule"]["monday"] == ["09:00-12:00", "13:00-17:00", "18:30-19:00"]
    client.put(
        f"{API}/doctors/me/availability",
        headers=doc,
        json={"availability_schedule": {d: HOURS for d in ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")}},
    )

    # A new patient is accepted with a first visit at 09:00 in ten days
    pat, pid = _new_patient(client)
    directory = client.get(f"{API}/doctors/directory", headers=pat).json()["doctors"]
    cardio_id = _doctor_id(client, directory, doc)
    req = client.post(f"{API}/care-requests", headers=pat, json={"doctor_id": cardio_id, "consultation_need": "Palpitations on climbing stairs"})
    day = datetime.now(timezone.utc).date() + timedelta(days=10)
    first = client.post(
        f"{API}/care-requests/{req.json()['id']}/accept",
        headers=doc,
        json={"scheduled_start": _at(day, 9), "duration_minutes": 30, "visit_location": "Cardiology OPD, Room 3"},
    )
    assert first.status_code == 200, first.text
    first_id = first.json()["first_appointment"]["id"]

    # The patient sees the doctor's day: their own visit, the lunch break and free slots
    cal = client.get(f"{API}/doctors/{cardio_id}/calendar", headers=pat, params={"start_date": day.isoformat(), "days": 1}).json()
    row = _day(cal, day)
    assert row["working_hours"] == HOURS and not row["is_day_off"]
    assert len(row["slots"]) == 16  # 09:00 to 17:00, break included
    assert _slot(row, "09:00")["status"] == "booked" and _slot(row, "09:00")["mine"] is True
    assert _slot(row, "12:00")["status"] == "break"
    assert _slot(row, "10:00")["status"] == "available"
    assert "patient_name" not in _slot(row, "09:00")

    # Patients cannot book straight into the diary or move a visit themselves
    direct = {"doctor_id": cardio_id, "scheduled_start": _at(day, 10), "scheduled_end": _at(day, 10, 30), "appointment_type": "in_person", "reason": "Review"}
    assert client.post(f"{API}/appointments", headers=pat, json=direct).status_code == 403
    assert client.patch(f"{API}/appointments/{first_id}", headers=pat, json={"scheduled_start": _at(day, 11)}).status_code == 403

    # Follow-up requests must use a free working slot
    body = {"kind": "follow_up", "doctor_id": cardio_id, "appointment_type": "in_person", "reason": "Review ECG", "tz_offset_minutes": 0}
    assert client.post(f"{API}/appointment-requests", headers=pat, json={**body, "scheduled_start": _at(day, 12)}).status_code == 409
    assert client.post(f"{API}/appointment-requests", headers=pat, json={**body, "scheduled_start": _at(day, 9)}).status_code == 409
    assert client.post(f"{API}/appointment-requests", headers=pat, json={**body, "scheduled_start": _at(day, 19)}).status_code == 409
    fu = client.post(f"{API}/appointment-requests", headers=pat, json={**body, "scheduled_start": _at(day, 10)})
    assert fu.status_code == 201, fu.text
    assert fu.json()["status"] == "pending"

    # The slot is held as requested; the doctor sees who asked
    row = _day(client.get(f"{API}/doctors/{cardio_id}/calendar", headers=pat, params={"start_date": day.isoformat(), "days": 1}).json(), day)
    assert _slot(row, "10:00")["status"] == "requested" and _slot(row, "10:00")["mine"] is True
    mine = client.get(f"{API}/doctors/me/schedule", headers=doc, params={"start_date": day.isoformat(), "days": 1}).json()
    assert _slot(_day(mine, day), "10:00")["patient_name"] == "Asha Kumar"
    assert _slot(_day(mine, day), "09:00")["patient_name"] == "Asha Kumar"
    assert any(n["category"] == "appointment" and "follow-up" in n["title"].lower() for n in client.get(f"{API}/notifications", headers=doc).json())

    # Accepting creates the follow-up visit
    ok = client.post(f"{API}/appointment-requests/{fu.json()['id']}/accept", headers=doc)
    assert ok.status_code == 200, ok.text
    appts = client.get(f"{API}/appointments", headers=pat).json()
    follow = next(a for a in appts if a["id"] == ok.json()["appointment"]["id"])
    assert follow["is_follow_up"] is True and follow["status"] == "scheduled"
    assert client.post(f"{API}/appointment-requests/{fu.json()['id']}/accept", headers=doc).status_code == 409

    # Moving the first visit: one open request at a time; a decline leaves the visit unchanged
    move = {"kind": "reschedule", "appointment_id": first_id, "tz_offset_minutes": 0}
    r1 = client.post(f"{API}/appointment-requests", headers=pat, json={**move, "scheduled_start": _at(day, 11)})
    assert r1.status_code == 201, r1.text
    assert client.post(f"{API}/appointment-requests", headers=pat, json={**move, "scheduled_start": _at(day, 14)}).status_code == 409
    declined = client.post(f"{API}/appointment-requests/{r1.json()['id']}/decline", headers=doc, json={"reason": "Theatre list that morning"})
    assert declined.json()["status"] == "declined"
    still = next(a for a in client.get(f"{API}/appointments", headers=pat).json() if a["id"] == first_id)
    assert still["scheduled_start"].startswith(_at(day, 9)[:16])

    # The doctor's own follow-up cannot double-book a slot
    clash = client.post(f"{API}/follow-ups", headers=doc, json={"patient_id": pid, "scheduled_start": _at(day, 10), "mode": "in_person", "reason": "Recheck"})
    assert clash.status_code == 409

    # A second request is accepted and the visit moves (patient can still cancel)
    r2 = client.post(f"{API}/appointment-requests", headers=pat, json={**move, "scheduled_start": _at(day, 14)})
    assert client.post(f"{API}/appointment-requests/{r2.json()['id']}/accept", headers=doc).status_code == 200
    moved = next(a for a in client.get(f"{API}/appointments", headers=pat).json() if a["id"] == first_id)
    assert moved["scheduled_start"].startswith(_at(day, 14)[:16])
    assert client.patch(f"{API}/appointments/{first_id}", headers=pat, json={"status": "cancelled", "cancellation_reason": "Travelling"}).status_code == 200

    listed = client.get(f"{API}/appointment-requests", headers=pat).json()
    assert {r["status"] for r in listed} == {"accepted", "declined"}
    assert client.post(f"{API}/appointment-requests/{r1.json()['id']}/cancel", headers=pat).status_code == 409
