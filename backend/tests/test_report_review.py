"""AI & Report Review: values read from uploaded PDF reports, the patient's problem, condition overviews; chatbot knowledge."""
from tests.conftest import auth_headers
from tests.test_care_requests import API, CARDIO, DOCTOR, _doctor_id, _future, _new_patient


def make_pdf(lines: list[str]) -> bytes:
    """A minimal one-page text PDF."""
    def esc(t: str) -> str:
        return t.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    content = "BT /F1 11 Tf 50 800 Td 16 TL " + " ".join(f"({esc(l)}) Tj T*" for l in lines) + " ET"
    objs = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        f"<< /Length {len(content)} >>\nstream\n{content}\nendstream",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = b"%PDF-1.4\n"
    offsets = []
    for i, body in enumerate(objs, start=1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n{body}\nendobj\n".encode("latin-1")
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    out += "".join(f"{o:010d} 00000 n \n" for o in offsets).encode()
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return out


REPORT = [
    "CITY DIAGNOSTICS - Complete Blood Count",
    "Test Result Unit Reference",
    "Hemoglobin 9.2 g/dL 12.0 - 15.0",
    "Mean Corpuscular Hemoglobin (MCH) 24 pg 27 - 32",
    "Total Leucocyte Count 7800 /cumm 4000 - 11000",
    "Platelet Count 98000 /cumm 150000 - 450000",
    "HbA1c 7.8 % 4.0 - 5.6",
    "TSH 2.1 mIU/L 0.4 - 4.5",
    "Dengue NS1 Antigen : Positive",
]


def _accepted_patient(client):
    pat, pid = _new_patient(client)
    doc = auth_headers(client, DOCTOR)
    directory = client.get(f"{API}/doctors/directory", headers=pat).json()["doctors"]
    req = client.post(
        f"{API}/care-requests",
        headers=pat,
        json={"doctor_id": _doctor_id(client, directory, doc), "consultation_need": "Fever and tiredness for a week",
              "preliminary_symptoms": "fever 101F, body pain, feeling weak", "date_of_birth": "1992-03-04", "biological_sex": "female"},
    )
    assert client.post(f"{API}/care-requests/{req.json()['id']}/accept", headers=doc,
                       json={"scheduled_start": _future(700), "visit_location": "OPD 2"}).status_code == 200
    return pat, pid, doc


def test_report_review_reads_uploaded_pdf(client):
    pat, pid, doc = _accepted_patient(client)

    # Nothing uploaded yet
    empty = client.get(f"{API}/ai/patients/{pid}/report-review", headers=doc).json()
    assert empty["documents"] == [] and "No reports" in empty["issue_summary"]

    up = client.post(
        f"{API}/documents/upload",
        headers=pat,
        data={"patient_id": pid, "title": "CBC and sugar", "category": "lab_report"},
        files={"file": ("cbc.pdf", make_pdf(REPORT), "application/pdf")},
    )
    assert up.status_code == 201, up.text

    review = client.get(f"{API}/ai/patients/{pid}/report-review", headers=doc).json()
    assert review["patient"]["biological_sex"] == "female" and review["patient"]["age"] >= 30
    report = review["documents"][0]
    assert report["title"] == "CBC and sugar" and report["read_status"] == "read"
    found = {f["key"]: f for f in report["findings"]}
    assert found["haemoglobin"]["value"] == 9.2 and found["haemoglobin"]["status"] == "low"
    assert found["haemoglobin"]["reference_source"] == "range printed on the report"
    assert found["hba1c"]["status"] == "high"
    assert found["platelets"]["value"] == 0.98 and found["platelets"]["status"] == "low"
    assert found["wbc"]["status"] == "normal" and found["tsh"]["status"] == "normal"
    assert found["q:Dengue NS1"]["status"] == "positive"
    assert report["abnormal_count"] == 4

    # What the patient is facing, and the conditions the evidence points to
    assert "Fever and tiredness" in review["issue_summary"] and "haemoglobin" in review["issue_summary"]
    kinds = {p["kind"] for p in review["issue_points"]}
    assert {"need", "lab"} <= kinds
    names = [c["id"] for c in review["conditions"]]
    assert "dengue" in names and "anaemia" in names and "diabetes" in names
    dengue = next(c for c in review["conditions"] if c["id"] == "dengue")
    assert dengue["overview"] and dengue["red_flags"] and any("NS1" in e for e in dengue["evidence"])

    # Only doctors caring for the patient; patients can't call it
    assert client.get(f"{API}/ai/patients/{pid}/report-review", headers=auth_headers(client, CARDIO)).status_code == 403
    assert client.get(f"{API}/ai/patients/{pid}/report-review", headers=pat).status_code == 403

    # The patient can ask the assistant about their reports
    mine = client.post(f"{API}/ai/assistant", headers=pat, json={"question": "what do my lab reports show?", "language": "en"}).json()
    assert mine["intent"] == "my_reports" and "Haemoglobin" in mine["reply"] and "low" in mine["reply"]

    def ask(q):
        return client.post(f"{API}/ai/assistant", headers=pat, json={"question": q, "language": "en"}).json()

    assert ask("what did my latest report show?")["intent"] == "my_reports"
    # A diet question about a low value is answered (for the condition behind it), with the patient's own value
    eat = ask("my platelets are low in my report, what should I eat?")
    assert eat["intent"] == "health_info" and "Platelets: 0.98" in eat["reply"] and "fluids" in eat["reply"].lower()
    # NSAID while dengue-positive with low platelets: personal warning first
    ibu = ask("can I take ibuprofen for the fever?")
    assert ibu["reply"].startswith("⚠") and "Dengue NS1: positive" in ibu["reply"] and "Paracetamol" in ibu["reply"]
    hb = ask("what is a normal haemoglobin level?")
    assert "Haemoglobin: 9.2 g/dL — low" in hb["reply"]


def test_assistant_answers_general_health_questions(client):
    pat, _ = _new_patient(client)

    def ask(q: str, history: list | None = None, lang: str = "en") -> dict:
        r = client.post(f"{API}/ai/assistant", headers=pat, json={"question": q, "language": lang, "history": history or []})
        assert r.status_code == 200
        return r.json()

    head = ask("I have a headache since morning, what should I do?")
    assert head["intent"] == "health_info" and "Sorry you're dealing with" in head["reply"] and "What helps" in head["reply"]
    assert any(a["route"] == "/patient/symptoms" for a in head["suggested_actions"])

    diab = ask("what is diabetis?")  # misspelt
    assert diab["topic"] == "diabetes" and "insulin" in diab["reply"]
    follow = ask("what should I eat?", [{"role": "user", "text": "what is diabetis?"}, {"role": "bot", "text": diab["reply"]}])
    assert follow["topic"] == "diabetes" and "millets" in follow["reply"]

    hb = ask("what is a normal hemoglobin level")
    assert hb["topic"] == "lab_hb" and "13–17" in hb["reply"]
    preg = ask("is paracetamol safe in pregnancy?")
    assert "Pregnancy" in preg["reply"] and preg["follow_up_suggestions"]

    # Off-topic questions are declined honestly instead of answered with an unrelated leaflet
    off = ask("what is the capital of france")
    assert "not sure" in off["reply"] and off["sources"] == []

    ta = ask("எனக்கு காய்ச்சல் இருக்கிறது", lang="ta")
    assert ta["topic"] == "fever"
    assert ask("I have chest pain")["emergency_escalated"] is True
