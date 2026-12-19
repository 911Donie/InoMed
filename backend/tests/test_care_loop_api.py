"""End-to-end API tests for the Care Loop."""
from datetime import datetime, timedelta, timezone

import pytest

from app.models.care_loop import CommunityAdvisory
from app.models.features import DiseasePreventionGuide, SymptomLog
from app.models.organization import Doctor
from app.models.user import User
from tests.conftest import auth_headers

API = "/api/v1"
PATIENT = "patient.demo@unifiedcare.example"
PATIENT2 = "patient2.demo@unifiedcare.example"
DOCTOR = "doctor.verified@unifiedcare.example"
COLLEAGUE = "doctor.colleague@unifiedcare.example"
ADMIN = "admin.demo@unifiedcare.example"
HOSPITAL = "hospital.demo@unifiedcare.example"


def _pid(client, headers):
    return client.get(f"{API}/patients/me/ehr", headers=headers).json()["patient"]["id"]


def test_care_loop_access_is_isolated(client):
    pat, other, colleague = auth_headers(client, PATIENT), auth_headers(client, PATIENT2), auth_headers(client, COLLEAGUE)
    pid = _pid(client, pat)
    assert client.get(f"{API}/patients/{pid}/care-loop", headers=other).status_code == 403
    assert client.get(f"{API}/patients/{pid}/care-loop", headers=colleague).status_code == 403
    assert client.post(f"{API}/patients/{pid}/safety-check", headers=colleague, json={"items": [{"medication_name": "X"}]}).status_code == 403
    assert client.get(f"{API}/doctors/me/care-pulse", headers=pat).status_code == 403
    assert pid not in [p["patient_id"] for p in client.get(f"{API}/doctors/me/care-pulse", headers=colleague).json()]


def test_removed_features_are_gone(client):
    pat, doc = auth_headers(client, PATIENT), auth_headers(client, DOCTOR)
    for path in ("teach-back/me", "remedies/me"):
        assert client.get(f"{API}/{path}", headers=pat).status_code == 404
    assert client.post(f"{API}/public/say-it-back", json={"text": "every morning"}).status_code == 404
    assert client.post(f"{API}/community/advisories", headers=doc, json={"district": "Coimbatore", "syndrome": "fever"}).status_code == 404
    assert not {"understanding", "remedies"} & set(client.get(f"{API}/care-loop/me", headers=pat).json())


def test_allergy_conflict_blocks_signing_without_a_reason(client):
    pat, doc = auth_headers(client, PATIENT), auth_headers(client, DOCTOR)
    rx = {"patient_id": _pid(client, pat), "items": [{"medication_name": "Amoxicillin", "dosage": "500 mg", "frequency": "TDS", "duration_days": 5}]}
    blocked = client.post(f"{API}/prescriptions", headers=doc, json=rx)
    assert blocked.status_code == 409 and "Penicillin" in blocked.json()["detail"]
    signed = client.post(f"{API}/prescriptions", headers=doc, json={**rx, "safety_override_reason": "Allergy disproved by testing in 2025"})
    assert signed.status_code == 201, signed.text


def test_check_in_to_side_effect_link(client):
    pat, doc = auth_headers(client, PATIENT), auth_headers(client, DOCTOR)
    parsed = client.post(f"{API}/check-in/parse", headers=pat, json={"text": "இன்று தலைச்சுற்றல், 10க்கு 6"}).json()
    assert parsed["symptoms"][0]["key"] == "dizziness" and parsed["severity"] == 6 and parsed["onset_date"]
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
    assert {"open_attention", "possible_side_effect"} <= {r["code"] for r in lakshmi["reasons"]}
    assert by_name["DEMO Ravi Shankar"]["band"] == "steady"
    assert any(r["code"] == "silent" for r in by_name["DEMO Farida Begum"]["reasons"])


def test_radar_is_for_hospitals_and_admins(client, db_session):
    data = client.get(f"{API}/community/radar", headers=auth_headers(client, ADMIN)).json()
    cells = {(c["district"], c["syndrome"]): c for c in data["cells"]}
    rising = {k for k, c in cells.items() if c["status"] == "rising"}
    assert rising == {("Coimbatore", "fever"), ("Erode", "fever"), ("Madurai", "stomach")}
    assert cells[("Nilgiris", "stomach")]["current"] is None  # too few to show
    assert data["includes_demo_data"] is True
    assert client.get(f"{API}/community/radar", headers=auth_headers(client, HOSPITAL)).status_code == 200
    for who in (DOCTOR, PATIENT):
        assert client.get(f"{API}/community/radar", headers=auth_headers(client, who)).status_code == 403


def test_a_notice_already_sent_reaches_only_its_district(client, db_session):
    guide = db_session.query(DiseasePreventionGuide).filter_by(slug="dengue").one()
    doctor = db_session.query(Doctor).join(User, Doctor.user_id == User.id).filter(User.email == DOCTOR).one()
    notice = CommunityAdvisory(district="Coimbatore", syndrome="fever", guide_id=guide.id, published_by_doctor_id=doctor.id, expires_at=datetime.now(timezone.utc) + timedelta(days=3))
    db_session.add(notice)
    db_session.commit()
    try:
        seen = lambda who: [a["guide_slug"] for a in client.get(f"{API}/care-loop/me", headers=auth_headers(client, who)).json()["advisories"]]
        assert seen(PATIENT) == ["dengue"] and seen(PATIENT2) == []
    finally:
        db_session.delete(notice)
        db_session.commit()


@pytest.mark.parametrize("text, key, linked", [("Dizzy since yesterday, 6 out of 10", "dizziness", True), ("மூன்று நாட்களாகக் காய்ச்சல், 101.5 டிகிரி", "fever", False)])
def test_public_demo_stores_nothing(client, db_session, text, key, linked):
    before = db_session.query(SymptomLog).count()
    out = client.post(f"{API}/public/check-in", json={"text": text}).json()
    assert out["symptoms"][0]["key"] == key and bool(out["link"]) is linked
    assert db_session.query(SymptomLog).count() == before
    assert client.post(f"{API}/public/check-in", json={"text": "x" * 601}).status_code == 422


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
