"""The three real vendor libraries, talking to a small local server instead of the internet. No key, no cost."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading

import pytest

from app.ai import providers, service, tasks
from app.ai.providers import PROVIDERS, AIError, Photo
from app.models.ai_engine import AICallLog, AIProviderKey, PatientAIChoice
from app.models.organization import Patient
from app.models.user import User
from tests.conftest import auth_headers

API = "/api/v1"
NAMES = ["anthropic", "openai", "gemini"]


class Vendor:
    """What the fake server answers next, and everything it was sent."""

    def __init__(self):
        self.answer, self.status, self.state, self.requests = {"ready": True}, 200, "done", []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def _send(self, status, body):
                data = json.dumps(body).encode()
                self.send_response(status)
                self.send_header("content-type", "application/json")
                self.send_header("content-length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):
                if "anthropic-version" in self.headers:
                    self._send(200, {"data": [{"type": "model", "id": "claude-opus-5-5", "display_name": "x", "created_at": "2026-01-01T00:00:00Z"}], "has_more": False, "first_id": None, "last_id": None})
                elif "x-goog-api-key" in self.headers:
                    self._send(200, {"models": [{"name": "models/gemini-3.8-flash"}, {"name": "models/gemini-embedding-9"}]})
                else:
                    self._send(200, {"object": "list", "data": [{"id": i, "object": "model", "created": 1, "owned_by": "o"} for i in ("gpt-6.3-astra", "gpt-9-realtime", "text-embedding-3")]})

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["content-length"])))
                outer.requests.append({"path": self.path, "headers": {k.lower(): v for k, v in self.headers.items()}, "body": body})
                if outer.status != 200:
                    self._send(outer.status, {"error": {"message": "API key not valid: SECRET-KEY-1234", "type": "x", "code": outer.status, "status": "X"}, "type": "error"})
                    return
                text = outer.answer if isinstance(outer.answer, str) else json.dumps(outer.answer, ensure_ascii=False)
                if "messages" in self.path:
                    stop = {"done": "end_turn", "refused": "refusal", "cut": "max_tokens"}[outer.state]
                    self._send(200, {"id": "m", "type": "message", "role": "assistant", "model": body["model"], "content": [{"type": "text", "text": text}], "stop_reason": stop, "stop_sequence": None, "usage": {"input_tokens": 11, "output_tokens": 7}})
                elif "responses" in self.path:
                    part = {"type": "refusal", "refusal": "no"} if outer.state == "refused" else {"type": "output_text", "text": text, "annotations": []}
                    self._send(200, {
                        "id": "r", "object": "response", "created_at": 1, "model": body["model"], "status": "incomplete" if outer.state == "cut" else "completed",
                        "incomplete_details": {"reason": "max_output_tokens"} if outer.state == "cut" else None, "error": None, "instructions": None, "metadata": {}, "parallel_tool_calls": True, "tool_choice": "auto", "tools": [], "temperature": 1, "top_p": 1,
                        "output": [{"id": "o", "type": "message", "role": "assistant", "status": "completed", "content": [part]}],
                        "usage": {"input_tokens": 11, "output_tokens": 7, "total_tokens": 18, "input_tokens_details": {"cached_tokens": 0}, "output_tokens_details": {"reasoning_tokens": 0}},
                    })
                else:
                    state = {"done": "completed", "refused": "failed", "cut": "incomplete"}[outer.state]
                    self._send(200, {"id": "i", "object": "interaction", "model": body["model"], "status": state, "created": "2026-01-01T00:00:00Z", "updated": "2026-01-01T00:00:00Z", "steps": [{"type": "model_output", "content": [{"type": "text", "text": text}]}], "usage": {"total_input_tokens": 11, "total_output_tokens": 7, "total_tokens": 18}})

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()


@pytest.fixture()
def vendor(monkeypatch):
    v = Vendor()
    monkeypatch.setattr(service, "connect", lambda provider, key: PROVIDERS[provider](key, v.url + ("/v1" if provider == "openai" else "")))
    yield v
    v.server.shutdown()


def ask(vendor, name, photo=None):
    return providers.ask(service.connect(name, "SECRET-KEY-1234"), model=PROVIDERS[name].default_model, system="sys", text="hello", answer_type=tasks.HeardSymptoms, photo=photo)


@pytest.mark.parametrize("name", NAMES)
def test_every_engine_returns_a_checked_answer(vendor, name):
    vendor.answer = {"symptoms": [{"symptom": "fever", "quote": "hot"}]}
    value, raw = ask(vendor, name, Photo("image/jpeg", b"\xff\xd8\xffabc"))
    assert value.symptoms[0].symptom == "fever" and (raw.input_tokens, raw.output_tokens) == (11, 7)
    sent = vendor.requests[0]
    as_text = json.dumps(sent["body"])
    assert "/9j/YWJj" in as_text and "additionalProperties" in as_text  # the photo and the schema were sent
    assert "SECRET-KEY-1234" not in as_text and "SECRET-KEY-1234" not in sent["path"]
    if name == "anthropic":
        assert sent["body"]["fallbacks"] == "default" and sent["headers"]["anthropic-beta"] == "server-side-fallback-2026-07-01"
    else:
        assert sent["body"]["store"] is False


@pytest.mark.parametrize("name", NAMES)
@pytest.mark.parametrize("status,code", [(401, "bad_key"), (403, "no_access"), (404, "no_model"), (429, "busy"), (500, "busy")])
def test_every_failure_becomes_a_short_code_after_one_try(vendor, name, status, code):
    vendor.status = status
    with pytest.raises(AIError) as e:
        ask(vendor, name)
    assert e.value.code == code and "SECRET" not in str(e.value)
    assert len(vendor.requests) == 1


def test_gemini_reports_a_wrong_key_as_400(vendor):
    vendor.status = 400
    with pytest.raises(AIError) as e:
        ask(vendor, "gemini")
    assert e.value.code == "bad_key"


@pytest.mark.parametrize("name", NAMES)
def test_refused_cut_off_and_malformed_answers(vendor, name):
    for state, code in (("refused", "declined"), ("cut", "cut_off")):
        vendor.state = state
        with pytest.raises(AIError) as e:
            ask(vendor, name)
        assert e.value.code == code
    vendor.state, vendor.answer = "done", '{"symptoms": "none"}'
    with pytest.raises(AIError) as e:
        ask(vendor, name)
    assert e.value.code == "bad_answer"


@pytest.mark.parametrize("name", NAMES)
def test_unreachable_engine(name):
    with pytest.raises(AIError) as e:
        providers.ask(PROVIDERS[name]("k" * 10, "http://127.0.0.1:9"), model="m", system="s", text="t", answer_type=tasks.HeardSymptoms)
    assert e.value.code == "unreachable"


@pytest.mark.parametrize("name,wanted", [("anthropic", "claude-opus-5-5"), ("openai", "gpt-6.3-astra"), ("gemini", "gemini-3.8-flash")])
def test_model_list_leaves_out_models_that_cannot_chat(vendor, name, wanted):
    assert providers.list_models(service.connect(name, "SECRET-KEY-1234")) == [wanted]


# ---------------------------------------------------------------- admin choice and safeguards


@pytest.fixture()
def engine_on(client, vendor):
    admin = auth_headers(client, "admin.demo@unifiedcare.example")
    client.put(f"{API}/admin/ai/providers/openai", json={"api_key": "SECRET-KEY-1234"}, headers=admin)
    client.post(f"{API}/admin/ai/providers/openai/test", headers=admin)
    body = {"active_provider": "openai", "daily_limit": 500, "features": {f: True for f in service.FEATURES}}
    r = client.put(f"{API}/admin/ai", json=body, headers=admin)
    assert r.status_code == 200, r.text
    vendor.requests.clear()
    yield admin, body
    client.delete(f"{API}/admin/ai/providers/openai/key", headers=admin)
    client.put(f"{API}/admin/ai", json={**body, "active_provider": None}, headers=admin)


def test_only_admins_reach_the_engine_settings(client):
    for who in ("doctor.verified", "patient.demo", "hospital.demo"):
        h = auth_headers(client, f"{who}@unifiedcare.example")
        assert client.get(f"{API}/admin/ai", headers=h).status_code == 403
        assert client.put(f"{API}/admin/ai/providers/openai", json={"api_key": "x" * 12}, headers=h).status_code == 403


def test_key_is_encrypted_never_returned_and_needs_a_passing_test(client, vendor, db_session):
    admin = auth_headers(client, "admin.demo@unifiedcare.example")
    on = {"active_provider": "gemini", "daily_limit": 10, "features": {}}
    assert client.put(f"{API}/admin/ai", json=on, headers=admin).status_code == 409
    saved = client.put(f"{API}/admin/ai/providers/gemini", json={"api_key": "SECRET-KEY-1234"}, headers=admin)
    assert "SECRET" not in saved.text and [p for p in saved.json()["providers"] if p["id"] == "gemini"][0]["key_hint"] == "1234"
    assert client.put(f"{API}/admin/ai", json=on, headers=admin).status_code == 409  # saved but not tested

    vendor.status = 401
    bad = client.post(f"{API}/admin/ai/providers/gemini/test", headers=admin)
    assert [p for p in bad.json()["providers"] if p["id"] == "gemini"][0]["test_result"] == "bad_key" and "SECRET" not in bad.text
    vendor.status = 200
    assert client.get(f"{API}/admin/ai/providers/gemini/models", headers=admin).json() == {"models": ["gemini-3.8-flash"], "error": None}
    client.post(f"{API}/admin/ai/providers/gemini/test", headers=admin)
    assert client.put(f"{API}/admin/ai", json=on, headers=admin).json()["active_provider"] == "gemini"

    row = db_session.get(AIProviderKey, "gemini")
    assert "SECRET" not in row.encrypted_key
    assert "SECRET" not in client.get(f"{API}/admin/audit-logs", headers=admin).text
    gone = client.delete(f"{API}/admin/ai/providers/gemini/key", headers=admin).json()
    assert gone["active_provider"] is None


def test_ai_hears_dialect_but_cannot_invent_words(client, vendor, engine_on):
    farida = auth_headers(client, "farida.demo@unifiedcare.example")
    vendor.answer = {"symptoms": [
        {"symptom": "dizziness", "quote": "thala suthuthu"},
        {"symptom": "fever", "quote": "burning hot"},  # the patient never said this
    ]}
    r = client.post(f"{API}/check-in/parse", json={"text": "thala suthuthu, my number is 98400 12345 says Farida"}, headers=farida).json()
    assert [x["key"] for x in r["symptoms"]] == ["dizziness"] and r["engine"] == "OpenAI"
    # Name and number are gone before anything is sent
    assert vendor.requests[0]["body"]["input"][0]["content"][0]["text"] == "<patient_words>thala suthuthu, my number is [contact] says [name]</patient_words>"


def test_patient_can_say_no_and_limits_hold(client, vendor, engine_on, db_session):
    admin, body = engine_on
    h = auth_headers(client, "ravi.demo@unifiedcare.example")
    assert client.put(f"{API}/ai/my-choice", json={"allowed": False}, headers=h).json()["my_choice"] is False
    vendor.answer = {"symptoms": []}
    client.post(f"{API}/check-in/parse", json={"text": "I have fever"}, headers=h)
    assert vendor.requests == []
    client.put(f"{API}/ai/my-choice", json={"allowed": True}, headers=h)
    client.post(f"{API}/check-in/parse", json={"text": "I have fever"}, headers=h)
    assert len(vendor.requests) == 1

    client.put(f"{API}/admin/ai", json={**body, "features": {"listening": False}}, headers=admin)
    client.post(f"{API}/check-in/parse", json={"text": "I have fever"}, headers=h)
    client.put(f"{API}/admin/ai", json={**body, "daily_limit": 1}, headers=admin)
    client.post(f"{API}/check-in/parse", json={"text": "I have fever"}, headers=h)
    assert len(vendor.requests) == 1


def test_new_patients_have_not_agreed(db_session):
    p = db_session.query(Patient).join(User, Patient.user_id == User.id).filter(User.email == "patient2.demo@unifiedcare.example").one()
    assert db_session.get(PatientAIChoice, p.id) is None and service.patient_allows(db_session, p) is False


def test_outage_falls_back_to_the_rules_and_is_logged_without_content(client, vendor, engine_on, db_session):
    h = auth_headers(client, "ravi.demo@unifiedcare.example")
    vendor.status = 500
    r = client.post(f"{API}/check-in/parse", json={"text": "since yesterday I feel very dizzy, 6 out of 10"}, headers=h)
    assert r.status_code == 200 and r.json()["symptoms"][0]["key"] == "dizziness" and r.json()["engine"] is None
    log = db_session.query(AICallLog).order_by(AICallLog.created_at.desc()).first()
    assert log.result == "busy"
    assert not {"text", "question", "patient_id", "answer"} & set(AICallLog.__table__.columns.keys())


def test_ai_symptom_cannot_undo_a_no(client, vendor, engine_on):
    h = auth_headers(client, "ravi.demo@unifiedcare.example")
    vendor.answer = {"symptoms": [{"symptom": "fever", "quote": "fever"}, {"symptom": "dizziness", "quote": "the room goes round"}]}
    r = client.post(f"{API}/check-in/parse", json={"text": "no fever but the room goes round"}, headers=h).json()
    assert [s["key"] for s in r["symptoms"]] == ["dizziness"] and r["engine"] == "OpenAI"


def _chat(client, headers, question, **more):
    return client.post(f"{API}/ai/assistant", json={"question": question, "language": "en", **more}, headers=headers).json()


def test_chatbot_uses_the_engine_and_model_the_admin_chose(client, vendor, engine_on, db_session):
    """Also where no guide or note matches, for prevention, for small talk and for questions about a medicine."""
    h = auth_headers(client, "patient.demo@unifiedcare.example")
    db_session.query(AIProviderKey).filter_by(provider="openai").one().model = "the-admins-model"
    db_session.commit()
    vendor.answer = {"emergency": False, "reply": "From the engine.", "used_sources": []}
    questions = ["hello", "Why do we yawn?", "How do I prevent dengue?", "How can I prevent acidity?", "What helps with a headache?", "Can I eat grapefruit with amlodipine?"]
    for q in questions:
        vendor.requests.clear()
        r = _chat(client, h, q)
        assert r["reply"].startswith("From the engine.") and r["engine"] == "OpenAI", q
        assert [x["body"]["model"] for x in vendor.requests] == ["the-admins-model"], q
        assert r["sources"] == []  # nothing is shown as a source when the engine used none
    assert "From your prescription:" in r["reply"] and "5 mg" in r["reply"]  # added here, never sent
    assert "5 mg" not in json.dumps(vendor.requests[0]["body"])


def test_chatbot_answers_from_the_record_without_the_engine(client, vendor, engine_on):
    h = auth_headers(client, "patient.demo@unifiedcare.example")
    for q in ("What are my current medicines?", "When is my next appointment?", "who is my doctor?", "what medicine should I take now?", "When do I take amlodipine?"):
        assert not _chat(client, h, q).get("engine"), q
    assert vendor.requests == []


def test_chatbot_drops_invented_sources_and_doses(client, vendor, engine_on):
    h = auth_headers(client, "patient.demo@unifiedcare.example")
    vendor.answer = {"emergency": False, "reply": "Empty standing water every week.", "used_sources": [1]}
    good = _chat(client, h, "How do I prevent dengue?")
    assert good["reply"].startswith("Empty standing water") and good["engine"] == "OpenAI" and len(good["sources"]) == 1
    for bad in ({"reply": "Drink bleach.", "used_sources": [9]}, {"reply": "Take 650 mg of paracetamol.", "used_sources": []}):
        vendor.answer = {"emergency": False, **bad}
        r = _chat(client, h, "How do I prevent dengue?")
        assert bad["reply"] not in r["reply"] and r["engine"] is None and r["ai_why"] == "rejected"
    assert not tasks.names_a_dose("Aim for an LDL below 100 mg/dL.")
    assert not tasks.names_a_dose("500 mg is a common strength.", "Is 500 mg a lot?")


def test_emergencies_never_depend_on_the_engine(client, vendor, engine_on):
    h = auth_headers(client, "patient.demo@unifiedcare.example")
    assert _chat(client, h, "I have chest pain")["emergency_escalated"]
    assert vendor.requests == []  # it never waits for an AI
    vendor.answer = {"emergency": True, "reply": "Wait and see.", "used_sources": []}
    r = _chat(client, h, "My face is drooping on one side all of a sudden")
    assert r["emergency_escalated"] and "108" in r["reply"] and "Wait" not in r["reply"]


def test_chatbot_says_why_the_engine_did_not_answer(client, vendor, engine_on):
    new = auth_headers(client, "patient2.demo@unifiedcare.example")
    r = _chat(client, new, "Why do we yawn?")
    assert r["ai_why"] == "not_allowed" and vendor.requests == []
    vendor.status = 500
    r = _chat(client, auth_headers(client, "patient.demo@unifiedcare.example"), "hello")
    assert r["ai_why"] == "busy" and r["intent"] == "greeting" and r["reply"]


def test_strip_photo_is_read_by_ai_and_judged_by_rules(client, vendor, engine_on):
    h = auth_headers(client, "patient.demo@unifiedcare.example")
    vendor.answer = {"readable": True, "brand": "Amlong", "ingredients": ["Amlodipine Besylate IP"], "strength": "10 mg", "expiry_month": 8, "expiry_year": 2031}
    files = {"photo": ("s.jpg", b"\xff\xd8\xffabc", "image/jpeg")}
    label = client.post(f"{API}/strip-check/photo", files=files, headers=h).json()["label"]
    result = client.post(f"{API}/strip-check", json=label, headers=h).json()
    assert result["verdict"] == "other_strength" and result["prescribed"]["dosage"] == "5 mg"
    assert client.post(f"{API}/strip-check/photo", files={"photo": ("s.jpg", b"<svg/>", "image/jpeg")}, headers=h).status_code == 415
    vendor.answer = {**vendor.answer, "readable": False}
    assert client.post(f"{API}/strip-check/photo", files=files, headers=h).json() == {"label": None, "why": "unreadable"}


def test_simulated_patient_uses_ai_but_rules_decide_what_was_covered(client, vendor, engine_on):
    doctor = auth_headers(client, "doctor.verified@unifiedcare.example")
    pid = next(p["patient_id"] for p in client.get(f"{API}/doctors/me/care-pulse", headers=doctor).json() if "Lakshmi" in p["name"])
    vendor.answer = {"reply": "சரி டாக்டர்", "reply_in_english": "Okay doctor", "advice": "Say before food."}
    item = {"medication_name": "Glimepiride", "dosage": "2 mg", "frequency": "Once daily", "duration_days": 30, "food_timing": "before_food", "timing_slots": ["morning"]}
    r = client.post(f"{API}/patients/{pid}/rehearsal/practise", json={"item": item, "said": "Take it every morning after food for your sugar"}, headers=doctor).json()
    assert r["engine"] == "OpenAI" and r["reply"] == "சரி டாக்டர்"
    assert r["topics"]["food"] == "wrong" and r["topics"]["timing"] == "covered" and r["topics"]["missed_dose"] == "missing"
    sent = json.dumps(vendor.requests[0]["body"], ensure_ascii=False)
    assert "Lakshmi" not in sent and "DEMO-UC" not in sent


def test_assistant_gets_the_notes_and_the_question_but_not_the_record(client, vendor, engine_on):
    h = auth_headers(client, "patient.demo@unifiedcare.example")
    vendor.answer = {"emergency": False, "reply": "Rest and drink water.", "used_sources": [1]}
    body = {"question": "What helps with a headache?", "language": "en", "history": [
        {"role": "user", "text": "I slept badly"}, {"role": "bot", "text": "Your medicine is Amlodipine 5 mg"},
    ]}
    r = client.post(f"{API}/ai/assistant", json=body, headers=h).json()
    assert r["reply"].startswith("Rest and drink water.") and r["engine"] == "OpenAI"
    sent = json.dumps(vendor.requests[-1]["body"])
    assert "slept badly" in sent and "headache" in sent.lower()
    assert "Amlodipine" not in sent and "Penicillin" not in sent
    assert "personal_note" not in r and "general_text" not in r


def test_report_summary_needs_consent_and_may_not_invent_numbers(client, vendor, engine_on, db_session):
    doctor = auth_headers(client, "doctor.verified@unifiedcare.example")
    patient = db_session.query(Patient).join(User, Patient.user_id == User.id).filter(User.email == "patient.demo@unifiedcare.example").one()
    url = f"{API}/ai/patients/{patient.id}/report-review"

    vendor.answer = {"summary": "The patient needs a blood pressure review."}
    good = client.get(url, headers=doctor).json()
    assert good["provider"] == "llm" and good["issue_summary"] == "The patient needs a blood pressure review."
    assert patient.medical_record_number not in json.dumps(vendor.requests[-1]["body"])

    vendor.answer = {"summary": "Creatinine is 98765."}
    assert client.get(url, headers=doctor).json()["provider"] == "rule_based"

    choice = db_session.get(PatientAIChoice, patient.id)
    choice.allowed = False
    db_session.commit()
    try:
        vendor.requests.clear()
        assert client.get(url, headers=doctor).json()["provider"] == "rule_based" and vendor.requests == []
    finally:
        choice.allowed = True
        db_session.commit()
