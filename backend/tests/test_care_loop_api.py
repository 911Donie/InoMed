"""End-to-end API tests for the Care Loop."""
import pytest

from app.models.care_loop import TeachBackSession
from app.models.clinical import PrescriptionItem
from tests.conftest import auth_headers

API = "/api/v1"
PATIENT = "patient.demo@unifiedcare.example"
PATIENT2 = "patient2.demo@unifiedcare.example"
DOCTOR = "doctor.verified@unifiedcare.example"
COLLEAGUE = "doctor.colleague@unifiedcare.example"
ADMIN = "admin.demo@unifiedcare.example"


def _pid(client, headers):
    return client.get(f"{API}/patients/me/ehr", headers=headers).json()["patient"]["id"]


def _amlodipine(client, headers):
    return next(t for t in client.get(f"{API}/teach-back/me", headers=headers).json() if t["medicine"] == "Amlodipine")


def _start(client, headers):
    item = _amlodipine(client, headers)
    r = client.post(f"{API}/teach-back/start", headers=headers, json={"prescription_item_id": item["prescription_item_id"]})
    assert r.status_code == 201, r.text
    return r.json()


def test_say_it_back_full_loop(client, db_session):
    pat, doc = auth_headers(client, PATIENT), auth_headers(client, DOCTOR)
    pid = _pid(client, pat)
    s = _start(client, pat)
    assert s["status"] == "in_progress"
    assert all(t["teach"] is None for t in s["topics"])  # no answers leak before the patient has tried

    said = client.post(f"{API}/teach-back/{s['id']}/say", headers=pat, json={"text": "காலையில் சாப்பிடுவதற்கு முன், சரியானதும் நிறுத்திடுவேன்"}).json()
    topics = {t["topic"]: t for t in said["topics"]}
    assert topics["timing"]["status"] == "understood"
    assert topics["food"]["status"] == "reteach" and topics["food"]["first_said"]["en"] == "Before food"
    assert "after food" in topics["food"]["teach"]["en"]
    assert topics["stopping"]["status"] == "reteach"
    assert topics["purpose"]["status"] == "open" and topics["purpose"]["teach"] is None

    # Saying it twice is not allowed, and neither is answering something that is settled or not offered
    assert client.post(f"{API}/teach-back/{s['id']}/say", headers=pat, json={"text": "morning"}).status_code == 409
    assert client.post(f"{API}/teach-back/{s['id']}/answer", headers=pat, json={"topic": "timing", "option_id": "night"}).status_code == 409
    assert client.post(f"{API}/teach-back/{s['id']}/answer", headers=pat, json={"topic": "food", "option_id": "nope"}).status_code == 400

    item = db_session.get(TeachBackSession, __import__("uuid").UUID(s["id"])).prescription_item_id
    days = db_session.get(PrescriptionItem, item).duration_days
    right = {"purpose": "antihypertensive", "food": "after_food", "duration": str(days), "missed_dose": "skip"}
    view = said
    while view["next_question"]:
        topic = view["next_question"]["topic"]
        choice = right.get(topic, "half")  # "stopping" stays wrong
        view = client.post(f"{API}/teach-back/{s['id']}/answer", headers=pat, json={"topic": topic, "option_id": choice}).json()
        assert view["correct"] is (topic != "stopping")
    assert view["status"] == "completed" and view["needs_attention"] is True
    assert (view["first_try_percent"], view["final_percent"]) == (67, 83)

    # The doctor was told without clinical detail, and sees what was misunderstood in the patient's own words
    note = next(n for n in client.get(f"{API}/notifications", headers=doc).json() if n["category"] == "care_loop")
    assert "Amlodipine" not in note["title"] + note["message_preview"]
    loop = client.get(f"{API}/patients/{pid}/care-loop", headers=doc).json()
    amlo = next(u for u in loop["understanding"] if u["medicine"] == "Amlodipine")
    assert amlo["state"] == "done"
    stopping = next(t for t in amlo["last"]["topics"] if t["topic"] == "stopping")
    assert stopping["status"] == "needs_help" and stopping["first_said"]["en"].startswith("Stop it")
    assert any(r["code"] == "not_understood" for r in loop["pulse"]["reasons"])

    # The doctor can ask for a new check
    ask = client.post(f"{API}/patients/{pid}/teach-back-request", headers=doc, json={"prescription_item_id": amlo["prescription_item_id"]})
    assert ask.json()["status"] == "requested"
    assert _amlodipine(client, pat)["state"] == "requested"


def test_care_loop_access_is_isolated(client):
    pat, other, colleague = auth_headers(client, PATIENT), auth_headers(client, PATIENT2), auth_headers(client, COLLEAGUE)
    pid = _pid(client, pat)
    s = _start(client, pat)
    assert client.post(f"{API}/teach-back/{s['id']}/say", headers=other, json={"text": "morning"}).status_code == 404
    assert client.get(f"{API}/patients/{pid}/care-loop", headers=other).status_code == 403
    assert client.get(f"{API}/patients/{pid}/care-loop", headers=colleague).status_code == 403
    assert client.post(f"{API}/patients/{pid}/safety-check", headers=colleague, json={"items": [{"medication_name": "X"}]}).status_code == 403
    assert client.get(f"{API}/doctors/me/care-pulse", headers=pat).status_code == 403
    assert pid not in [p["patient_id"] for p in client.get(f"{API}/doctors/me/care-pulse", headers=colleague).json()]
    assert client.get(f"{API}/community/radar", headers=pat).status_code == 403


def test_remedy_guard_alerts_doctor_and_informs_prescribing(client):
    pat, doc = auth_headers(client, PATIENT), auth_headers(client, DOCTOR)
    pid = _pid(client, pat)
    r = client.post(f"{API}/remedies", headers=pat, json={"name": "அதிமதுரம் கஷாயம்", "how_taken": "Every night"})
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["severity"] == "avoid" and body["doctors_notified"] >= 1
    assert "Amlodipine" in body["flags"][0]["patient_message"]["hi"]
    assert client.post(f"{API}/remedies", headers=pat, json={"name": "mulethi"}).status_code == 409

    check = client.post(f"{API}/patients/{pid}/safety-check", headers=doc, json={"items": [{"medication_name": "Ramipril", "dosage": "5 mg"}, {"medication_name": "Amoxicillin", "dosage": "500 mg"}]}).json()
    assert check["severity"] == "stop"
    assert {"remedy_drug", "allergy"} <= {f["kind"] for f in check["flags"]}

    unknown = client.post(f"{API}/remedies", headers=pat, json={"name": "Village root powder"}).json()
    assert unknown["known_as"] is None and unknown["flags"] == []

    assert client.post(f"{API}/remedies/{body['id']}/stop", headers=auth_headers(client, PATIENT2)).status_code == 404
    assert client.post(f"{API}/remedies/{body['id']}/stop", headers=pat).json()["status"] == "stopped"


def test_allergy_conflict_blocks_signing_without_a_reason(client):
    pat, doc = auth_headers(client, PATIENT), auth_headers(client, DOCTOR)
    rx = {"patient_id": _pid(client, pat), "items": [{"medication_name": "Amoxicillin", "dosage": "500 mg", "frequency": "TDS", "duration_days": 5}]}
    blocked = client.post(f"{API}/prescriptions", headers=doc, json=rx)
    assert blocked.status_code == 409 and "Penicillin" in blocked.json()["detail"]
    signed = client.post(f"{API}/prescriptions", headers=doc, json={**rx, "safety_override_reason": "Allergy disproved by testing in 2025"})
    assert signed.status_code == 201, signed.text


def test_check_in_to_side_effect_link(client):
    pat, doc = auth_headers(client, PATIENT), auth_headers(client, DOCTOR)
    parsed = client.post(f"{API}/check-in/parse", headers=pat, json={"text": "இன்று தலைச்சுற்றல், 10க்கு 6, அதிமதுரம் குடித்தேன்"}).json()
    assert parsed["symptoms"][0]["key"] == "dizziness" and parsed["severity"] == 6 and parsed["onset_date"]
    assert parsed["remedies"][0]["key"] == "liquorice"
    client.post(f"{API}/symptoms", headers=pat, json={"symptom": parsed["symptoms"][0]["label"]["ta"], "severity": 6, "onset_date": parsed["onset_date"]})

    link = next(l for l in client.get(f"{API}/side-effects/me", headers=pat).json() if l["symptom_key"] == "dizziness")
    assert link["medicine"] == "Amlodipine" and link["naranjo"]["band"] == "possible"
    loop = client.get(f"{API}/patients/{_pid(client, pat)}/care-loop", headers=doc).json()
    assert any(r["code"] == "possible_side_effect" for r in loop["pulse"]["reasons"])
    assert "pulse" not in client.get(f"{API}/care-loop/me", headers=pat).json()


def test_care_pulse_is_sorted_and_explained(client):
    rows = client.get(f"{API}/doctors/me/care-pulse", headers=auth_headers(client, DOCTOR)).json()
    assert len(rows) >= 5
    assert [r["score"] for r in rows] == sorted((r["score"] for r in rows), reverse=True)
    by_name = {r["name"]: r for r in rows}
    lakshmi = by_name["DEMO Lakshmi Perumal"]
    assert {"not_understood", "remedy_caution", "possible_side_effect"} <= {r["code"] for r in lakshmi["reasons"]}
    assert by_name["DEMO Ravi Shankar"]["band"] == "steady"
    assert any(r["code"] == "silent" for r in by_name["DEMO Farida Begum"]["reasons"])


def test_radar_advisory_needs_a_rise_and_a_doctor(client):
    doc, pat, admin = auth_headers(client, DOCTOR), auth_headers(client, PATIENT), auth_headers(client, ADMIN)
    data = client.get(f"{API}/community/radar", headers=admin).json()
    cells = {(c["district"], c["syndrome"]): c for c in data["cells"]}
    rising = {k for k, c in cells.items() if c["status"] == "rising"}
    assert rising == {("Coimbatore", "fever"), ("Erode", "fever"), ("Madurai", "stomach")}
    assert cells[("Nilgiris", "stomach")]["current"] is None  # too few to show
    assert data["includes_demo_data"] is True

    fever = {"district": "Coimbatore", "syndrome": "fever"}
    assert client.post(f"{API}/community/advisories", headers=admin, json=fever).status_code == 403
    assert client.post(f"{API}/community/advisories", headers=doc, json={"district": "Chennai", "syndrome": "fever"}).status_code == 409
    ok = client.post(f"{API}/community/advisories", headers=doc, json=fever)
    assert ok.status_code == 201 and ok.json()["notified"] >= 3
    assert client.post(f"{API}/community/advisories", headers=doc, json=fever).status_code == 409
    mine = client.get(f"{API}/care-loop/me", headers=pat).json()["advisories"]
    assert [a["guide_slug"] for a in mine] == ["dengue"]
    elsewhere = client.get(f"{API}/care-loop/me", headers=auth_headers(client, PATIENT2)).json()["advisories"]
    assert elsewhere == []


@pytest.mark.parametrize("text, wrong", [("every morning after food for 30 days", set()), ("रात को खाने से पहले", {"timing", "food"})])
def test_public_demo_stores_nothing(client, db_session, text, wrong):
    before = db_session.query(TeachBackSession).count()
    out = client.post(f"{API}/public/say-it-back", json={"text": text}).json()
    assert {t["topic"] for t in out["topics"] if t["status"] == "reteach"} == wrong
    assert db_session.query(TeachBackSession).count() == before
    assert client.post(f"{API}/public/say-it-back", json={"text": "x" * 601}).status_code == 422


def test_opening_the_care_view_is_visible_in_the_patients_audit_log(client):
    pat, doc = auth_headers(client, PATIENT), auth_headers(client, DOCTOR)
    pid = _pid(client, pat)
    assert client.get(f"{API}/patients/{pid}/care-loop", headers=doc).status_code == 200
    log = client.get(f"{API}/patients/{pid}/audit-log", headers=pat).json()
    assert any(entry["action"] == "view_care_loop" for entry in log)


def test_editing_a_prescription_does_not_flag_its_own_medicines(client):
    doctor = auth_headers(client, "doctor.verified@unifiedcare.example")
    patient = client.get("/api/v1/patients/me/ehr", headers=auth_headers(client, "patient.demo@unifiedcare.example")).json()
    rx = next(r for r in patient["prescriptions"] if r["status"] == "active")
    item = {"medication_name": rx["items"][0]["medication_name"], "dosage": rx["items"][0]["dosage"]}
    kinds = lambda body: [f["kind"] for f in client.post(f"/api/v1/patients/{patient['patient']['id']}/safety-check", json=body, headers=doctor).json()["flags"]]
    assert "duplicate" in kinds({"items": [item]})
    assert "duplicate" not in kinds({"items": [item], "replaces_prescription_id": rx["id"]})


def test_saving_a_profile_works(client):
    h = auth_headers(client, "patient2.demo@unifiedcare.example")
    r = client.patch("/api/v1/auth/me", json={"preferred_language": "en"}, headers=h)
    assert r.status_code == 200, r.text
