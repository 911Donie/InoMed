"""Reading uploaded lab reports and summarising a patient's problem for the doctor.

* `extract_document()` reads the text of a PDF report (images are flagged for the doctor to open) and picks out
  common lab values, comparing each with the range printed on the report or a standard adult range.
* `build_report_review()` gathers what the patient came with, their symptoms, report findings, diagnoses and
  medicines into "what the patient is facing", plus overviews of the conditions the evidence points to.

Decision support only: the doctor reads the reports and makes the diagnosis.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import io
import re
from typing import Any

from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.ai import knowledge as kb, service, tasks
from app.models.clinical import Diagnosis, LaboratoryResult, MedicalDocument, Prescription, VitalMeasurement
from app.models.features import CareRequest, DocumentExtraction, SymptomLog
from app.models.organization import Patient
from app.models.user import User

PARSER_VERSION = 2
MAX_PDF_BYTES = 15 * 1024 * 1024
MAX_PAGES = 25

# name, line pattern, unit, (low, high) default adult range (female range where it differs), lines to skip
LABS: list[dict[str, Any]] = [
    {"name": "HbA1c", "key": "hba1c", "re": r"hba1c|glycated h|glycosylated h|\ba1c\b", "unit": "%", "range": (4.0, 5.6)},
    {"name": "Haemoglobin", "key": "haemoglobin", "re": r"h(a)?emoglobin|\bhb\b|\bhgb\b", "unit": "g/dL", "range": (13.0, 17.0), "female": (12.0, 15.0),
     "skip": r"corpuscular|\bmch|glycated|glycosylated|a1c|hba1c"},
    {"name": "Fasting glucose", "key": "fasting glucose", "re": r"fasting.{0,15}(sugar|glucose)|(sugar|glucose).{0,15}fasting|\bfbs\b|\bfbg\b", "unit": "mg/dL", "range": (70, 99)},
    {"name": "Post-meal glucose", "key": "post-meal glucose", "re": r"post.?prandial|\bppbs\b|\bppbg\b|(2|two).?h(ou)?rs?.{0,10}(sugar|glucose)", "unit": "mg/dL", "range": (70, 139)},
    {"name": "Random glucose", "key": "random glucose", "re": r"random.{0,15}(sugar|glucose)|\brbs\b", "unit": "mg/dL", "range": (70, 139)},
    {"name": "TSH", "key": "tsh", "re": r"\btsh\b|thyroid stimulating", "unit": "mIU/L", "range": (0.4, 4.5)},
    {"name": "LDL cholesterol", "key": "ldl cholesterol", "re": r"\bldl\b", "unit": "mg/dL", "range": (0, 99), "skip": r"vldl|ratio"},
    {"name": "HDL cholesterol", "key": "hdl cholesterol", "re": r"\bhdl\b", "unit": "mg/dL", "range": (40, 200), "skip": r"ratio"},
    {"name": "Triglycerides", "key": "triglycerides", "re": r"triglyceride", "unit": "mg/dL", "range": (0, 149)},
    {"name": "Total cholesterol", "key": "total cholesterol", "re": r"cholesterol", "unit": "mg/dL", "range": (0, 199), "skip": r"ldl|hdl|vldl|ratio|non.?hdl"},
    {"name": "Creatinine", "key": "creatinine", "re": r"creatinine", "unit": "mg/dL", "range": (0.7, 1.3), "female": (0.6, 1.1), "skip": r"clearance|ratio|urine"},
    {"name": "Urea", "key": "urea", "re": r"\burea\b", "unit": "mg/dL", "range": (15, 45), "skip": r"nitrogen|ratio"},
    {"name": "Uric acid", "key": "uric acid", "re": r"uric acid", "unit": "mg/dL", "range": (3.4, 7.0), "female": (2.4, 6.0)},
    {"name": "Platelets", "key": "platelets", "re": r"platelet", "unit": "lakh/µL", "range": (1.5, 4.5), "skip": r"mean platelet|\bmpv\b|distribution|pdw|pct"},
    {"name": "WBC (total count)", "key": "wbc", "re": r"\bwbc\b|\btlc\b|total (leu[ck]ocyte|wbc|white).{0,10}count|white blood cell|total count", "unit": "/µL", "range": (4000, 11000)},
    {"name": "Total bilirubin", "key": "total bilirubin", "re": r"bilirubin", "unit": "mg/dL", "range": (0.3, 1.2), "skip": r"direct|indirect|conjugated"},
    {"name": "ALT (SGPT)", "key": "alt (sgpt)", "re": r"\bsgpt\b|\balt\b|alanine", "unit": "U/L", "range": (0, 40)},
    {"name": "AST (SGOT)", "key": "ast (sgot)", "re": r"\bsgot\b|\bast\b|aspartate", "unit": "U/L", "range": (0, 40)},
    {"name": "Vitamin D", "key": "vitamin d", "re": r"vitamin\s*d|25.?oh|25.?hydroxy", "unit": "ng/mL", "range": (30, 100)},
    {"name": "Vitamin B12", "key": "vitamin b12", "re": r"vitamin\s*b\s*-?\s*12|\bb12\b|cobalamin", "unit": "pg/mL", "range": (200, 900)},
    {"name": "Ferritin", "key": "ferritin", "re": r"ferritin", "unit": "ng/mL", "range": (20, 300)},
    {"name": "ESR", "key": "esr", "re": r"\besr\b|erythrocyte sedimentation", "unit": "mm/hr", "range": (0, 20)},
    {"name": "CRP", "key": "crp", "re": r"\bcrp\b|c.?reactive", "unit": "mg/L", "range": (0, 6)},
    {"name": "Sodium", "key": "sodium", "re": r"\bsodium\b|\bna\+?\b", "unit": "mmol/L", "range": (135, 145)},
    {"name": "Potassium", "key": "potassium", "re": r"potassium|\bk\+\b", "unit": "mmol/L", "range": (3.5, 5.1)},
]

# Tests reported as positive / negative
QUALITATIVE = [
    {"name": "Dengue NS1", "re": r"ns\s*1", "topic": "dengue"},
    {"name": "Dengue IgM", "re": r"dengue.{0,20}igm", "topic": "dengue"},
    {"name": "Malaria", "re": r"malaria|plasmodium|falciparum|vivax", "topic": "malaria"},
    {"name": "Typhoid (Widal / Typhidot)", "re": r"widal|typhidot|salmonella|s\.\s*typhi", "topic": "typhoid"},
    {"name": "COVID-19", "re": r"covid|sars.?cov", "topic": "covid"},
]
_POSITIVE = re.compile(r"\b(positive|reactive|detected|present)\b")
_NEGATIVE = re.compile(r"\b(negative|non.?reactive|not detected|absent)\b")

_NUM = re.compile(r"(?<![\w.])(\d{1,6}(?:,\d{3})*(?:\.\d+)?)")
_RANGE = re.compile(r"(\d+(?:\.\d+)?)\s*(?:-|–|to)\s*(\d+(?:\.\d+)?)")


def _to_float(text: str) -> float | None:
    try:
        return float(text.replace(",", ""))
    except ValueError:
        return None


def _normalise(key: str, value: float) -> float:
    if key == "platelets":
        if value >= 1000:  # 250000 per µL
            return round(value / 100000, 2)
        if value >= 10:  # 250 ×10³/µL
            return round(value / 100, 2)
    if key == "wbc" and value < 100:  # 7.2 ×10³/µL
        return value * 1000
    return value


def parse_lab_values(text: str, sex: str | None = None) -> list[dict]:
    """Lab values found in report text, each flagged low / normal / high."""
    found: dict[str, dict] = {}
    for raw in (text or "").splitlines():
        line = raw.strip()
        low = line.lower()
        if len(low) < 3 or len(low) > 220:
            continue
        for lab in LABS:
            if lab["key"] in found:
                continue
            m = re.search(lab["re"], low)
            if not m or (lab.get("skip") and re.search(lab["skip"], low)):
                continue
            after = low[m.end():]
            nums = [(_to_float(n.group(1)), n) for n in _NUM.finditer(after)]
            nums = [(v, n) for v, n in nums if v is not None]
            if not nums:
                break
            value, match = nums[0]
            # A number right after "b12" or "25-oh" is part of the name, not the result
            if lab["key"] == "vitamin d" and value in (25.0,) and len(nums) > 1:
                value, match = nums[1]
            rest = after[match.end():]
            ref_lo, ref_hi = (lab.get("female") if sex == "female" and lab.get("female") else lab["range"])
            printed = _RANGE.search(rest)
            ref_source = "standard adult range"
            value_n = _normalise(lab["key"], value)
            if printed:
                lo, hi = _to_float(printed.group(1)), _to_float(printed.group(2))
                if lo is not None and hi is not None and hi > lo:
                    lo_n, hi_n = _normalise(lab["key"], lo), _normalise(lab["key"], hi)
                    # Use the printed range only when it is in the same units as the value
                    if lo_n * 0.2 <= value_n <= hi_n * 5:
                        ref_lo, ref_hi, ref_source = lo_n, hi_n, "range printed on the report"
            status = "low" if value_n < ref_lo else "high" if value_n > ref_hi else "normal"
            if re.search(r"\b(h|high)\s*$", rest.strip()[:6]) and status == "normal":
                status = "high"
            found[lab["key"]] = {
                "test": lab["name"],
                "key": lab["key"],
                "value": value_n,
                "unit": lab["unit"],
                "reference": f"{ref_lo:g}–{ref_hi:g} {lab['unit']}",
                "reference_source": ref_source,
                "status": status,
                "line": line[:160],
            }
            break
        for q in QUALITATIVE:
            key = f"q:{q['name']}"
            if key in found or not re.search(q["re"], low):
                continue
            if _NEGATIVE.search(low):
                found[key] = {"test": q["name"], "key": key, "value": "Negative", "unit": "", "reference": "Negative", "status": "normal", "line": line[:160]}
            elif _POSITIVE.search(low):
                found[key] = {"test": q["name"], "key": key, "value": "Positive", "unit": "", "reference": "Negative", "status": "positive", "topic": q["topic"], "line": line[:160]}
    order = {"positive": 0, "high": 1, "low": 1, "normal": 2}
    return sorted(found.values(), key=lambda f: order.get(f["status"], 3))


def _pdf_text(raw: bytes) -> str:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(raw))
    pages = []
    for page in reader.pages[:MAX_PAGES]:
        try:
            pages.append(page.extract_text() or "")
        except Exception:
            continue
    return "\n".join(pages)


def extract_document(db: Session, doc: MedicalDocument, sex: str | None) -> DocumentExtraction:
    """Read a report once and cache the text and lab values."""
    from app.services.storage import storage_service

    cached = db.get(DocumentExtraction, doc.id)
    if cached and cached.parser_version == PARSER_VERSION:
        return cached
    status, text, findings = "error", None, []
    if doc.mime_type != "application/pdf":
        status = "image"
    elif doc.file_size_bytes > MAX_PDF_BYTES:
        status = "too_large"
    else:
        try:
            text = _pdf_text(storage_service.load_decrypted(doc.storage_object_key))
            text = re.sub(r"[ \t]+", " ", text or "").strip()
            status = "read" if len(text) >= 20 else "no_text"
            findings = parse_lab_values(text, sex) if status == "read" else []
        except Exception:
            status = "error"
    if cached is None:
        cached = DocumentExtraction(document_id=doc.id, status=status)
        db.add(cached)
    cached.status = status
    cached.text_excerpt = (text or "")[:4000] or None
    cached.findings = findings
    cached.parser_version = PARSER_VERSION
    cached.extracted_at = datetime.now(timezone.utc)
    db.flush()
    return cached


def _age(dob: date | None) -> int | None:
    if not dob:
        return None
    t = date.today()
    return t.year - dob.year - ((t.month, t.day) < (dob.month, dob.day))


def _fmt_value(f: dict) -> str:
    v = f["value"]
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return f"{v} {f['unit']}".strip()


def _soft_lower(name: str) -> str:
    """Lower-case a name for mid-sentence use, but keep abbreviations (HbA1c, TSH, NS1) as written."""
    return " ".join(w if any(ch.isupper() for ch in w[1:]) or any(ch.isdigit() for ch in w) else w.lower() for w in name.split(" "))


def build_report_review(db: Session, patient: Patient, *, user: User, doctor_id=None) -> dict[str, Any]:
    patient_user = db.get(User, patient.user_id)
    sex = patient.biological_sex if patient.biological_sex in ("male", "female") else None

    docs = (
        db.query(MedicalDocument)
        .filter(MedicalDocument.patient_id == patient.id)
        .order_by(desc(MedicalDocument.created_at))
        .limit(25)
        .all()
    )
    documents = []
    all_findings: list[tuple[dict, MedicalDocument]] = []
    for d in docs:
        ext = extract_document(db, d, sex)
        findings = ext.findings or []
        for f in findings:
            all_findings.append((f, d))
        documents.append({
            "id": str(d.id),
            "title": d.title,
            "category": d.category,
            "document_origin": d.document_origin,
            "mime_type": d.mime_type,
            "file_size_bytes": d.file_size_bytes,
            "report_date": d.report_date.isoformat() if d.report_date else None,
            "uploaded_at": d.created_at.isoformat(),
            "notes": d.notes,
            "read_status": ext.status,
            "findings": findings,
            "abnormal_count": sum(1 for f in findings if f["status"] != "normal"),
            "excerpt": (ext.text_excerpt or "")[:700] or None,
        })
    db.commit()

    labs = (
        db.query(LaboratoryResult)
        .filter(LaboratoryResult.patient_id == patient.id)
        .order_by(desc(LaboratoryResult.collected_at))
        .limit(20)
        .all()
    )
    lab_rows = [
        {
            "test": l.test_name,
            "value": f"{l.result_text} {l.unit or ''}".strip(),
            "reference": l.reference_range_text,
            "status": "abnormal" if l.is_abnormal else "normal",
            "date": l.collected_at.isoformat() if l.collected_at else None,
        }
        for l in labs
    ]

    q = db.query(CareRequest).filter(CareRequest.patient_id == patient.id)
    if doctor_id:
        q = q.filter(CareRequest.doctor_id == doctor_id)
    care = q.order_by(desc(CareRequest.created_at)).first()
    since = datetime.now(timezone.utc) - timedelta(days=30)
    symptoms = (
        db.query(SymptomLog)
        .filter(SymptomLog.patient_id == patient.id, SymptomLog.created_at >= since)
        .order_by(desc(SymptomLog.created_at))
        .limit(8)
        .all()
    )
    diagnoses = db.query(Diagnosis).filter(Diagnosis.patient_id == patient.id, Diagnosis.clinical_status == "active").all()
    rxs = db.query(Prescription).filter(Prescription.patient_id == patient.id, Prescription.status == "active").all()
    vital = (
        db.query(VitalMeasurement)
        .filter(VitalMeasurement.patient_id == patient.id)
        .order_by(desc(VitalMeasurement.measured_at))
        .first()
    )

    # ---- What the patient is facing ----
    points: list[dict[str, str]] = []
    if care:
        points.append({"kind": "need", "text": f"Came for: {care.consultation_need}"})
        if care.preliminary_symptoms:
            points.append({"kind": "symptom", "text": f"Reported: {care.preliminary_symptoms}"})
        if care.observed_symptoms:
            points.append({"kind": "observed", "text": f"Observed at visit: {care.observed_symptoms}"})
    if symptoms:
        sym_txt = ", ".join(f"{s.symptom.lower()} {s.severity}/10" for s in symptoms[:5])
        worst = max(symptoms, key=lambda s: s.severity)
        points.append({"kind": "symptom", "text": f"Logged in the last 30 days: {sym_txt}" + (f" — highest triage: {worst.triage_level}" if worst.triage_level else "")})
    abnormal = [(f, d) for f, d in all_findings if f["status"] != "normal"]
    if abnormal:
        txt = "; ".join(f"{f['test']} {f['status']} ({_fmt_value(f)}, ref {f['reference']})" if f["status"] != "positive" else f"{f['test']} positive" for f, _ in abnormal[:6])
        points.append({"kind": "lab", "text": f"Report findings: {txt}"})
    elif all_findings:
        points.append({"kind": "lab", "text": f"{len(all_findings)} lab value(s) read from the reports — all within range."})
    abnormal_labs = [l for l in labs if l.is_abnormal]
    if abnormal_labs:
        points.append({"kind": "lab", "text": "Recorded abnormal labs: " + "; ".join(f"{l.test_name} {l.result_text} {l.unit or ''}".strip() for l in abnormal_labs[:4])})
    if vital and vital.systolic_bp and vital.diastolic_bp:
        flag = " (raised)" if vital.systolic_bp >= 140 or vital.diastolic_bp >= 90 else ""
        points.append({"kind": "vital", "text": f"Latest BP {vital.systolic_bp}/{vital.diastolic_bp} mmHg{flag}"})
    if diagnoses:
        points.append({"kind": "diagnosis", "text": "Active diagnoses: " + ", ".join(d.condition_name for d in diagnoses)})
    if rxs:
        meds = [f"{it.medication_name}" + (f" ({it.purpose})" if it.purpose else "") for rx in rxs for it in rx.items]
        points.append({"kind": "medicine", "text": "On: " + ", ".join(meds[:6])})
    unread = [d for d in documents if d["read_status"] in ("image", "no_text", "error", "too_large")]
    if unread:
        points.append({"kind": "note", "text": f"{len(unread)} report(s) are images or scans that can't be read automatically — open them to review."})

    # ---- Conditions the evidence points to ----
    evidence: dict[str, list[str]] = {}

    def add(topic_id: str, why: str) -> None:
        if topic_id in kb.TOPICS and why not in evidence.setdefault(topic_id, []):
            evidence[topic_id].append(why)

    for d in diagnoses:
        for t in kb.find_topics(d.condition_name, kinds=("condition", "symptom"), limit=1):
            add(t["id"], f"Diagnosis on record: {d.condition_name}")
    for f, _ in abnormal:
        tid = f.get("topic") or kb.LAB_CONDITION.get((f["key"], f["status"]))
        if tid:
            add(tid, f"{f['test']} {f['status']} ({_fmt_value(f)})" if f["status"] != "positive" else f"{f['test']} positive")
    complaint_text = " ".join(filter(None, [care.consultation_need if care else None, care.preliminary_symptoms if care else None,
                                             care.observed_symptoms if care else None, *[s.symptom for s in symptoms]]))
    for t in kb.find_topics(complaint_text, kinds=("condition", "symptom"), limit=3):
        add(t["id"], "Matches the complaint")
    if vital and vital.systolic_bp and (vital.systolic_bp >= 140 or (vital.diastolic_bp or 0) >= 90):
        add("hypertension", f"BP {vital.systolic_bp}/{vital.diastolic_bp} mmHg")

    def weight(item: tuple[str, list[str]]) -> int:
        tid, why = item
        return sum(3 if w.startswith("Diagnosis") else 2 if "Matches" not in w else 1 for w in why) + (1 if kb.TOPICS[tid]["kind"] == "condition" else 0)

    conditions = []
    for tid, why in sorted(evidence.items(), key=weight, reverse=True)[:4]:
        card = kb.overview_card(tid)
        if card:
            card["evidence"] = why
            conditions.append(card)

    # ---- Narrative ----
    age = _age(patient.date_of_birth)
    who = ", ".join(filter(None, [f"{age} y" if age is not None else None, patient.biological_sex if patient.biological_sex != "unknown" else None]))
    narrative_parts = [f"{patient_user.full_name if patient_user else 'The patient'}{f' ({who})' if who else ''}"]
    if care:
        narrative_parts.append(f"came with \"{care.consultation_need.strip().rstrip('.')}\"")
    if symptoms:
        narrative_parts.append(f"and has logged {len(symptoms)} symptom(s) in the last 30 days")
    narrative = " ".join(narrative_parts) + "."
    if abnormal:
        narrative += " Uploaded reports show " + ", ".join(
            (f"{f['status']} {_soft_lower(f['test'])} ({_fmt_value(f)})" if f["status"] != "positive" else f"a positive {f['test']}") for f, _ in abnormal[:4]
        ) + "."
    elif all_findings:
        narrative += " Lab values read from the uploaded reports are within range."
    elif documents:
        narrative += " No lab values could be read automatically from the uploaded reports."
    else:
        narrative += " No reports have been uploaded yet."
    if conditions:
        narrative += " The evidence points towards " + ", ".join(_soft_lower(c["name"]) for c in conditions[:3]) + " — for the doctor to confirm or rule out."

    provider = "rule_based"
    llm_text = _ai_narrative(db, user, patient, points, conditions, who)
    if llm_text:
        narrative, provider = llm_text, "llm"

    return {
        "patient": {
            "id": str(patient.id),
            "full_name": patient_user.full_name if patient_user else None,
            "age": age,
            "biological_sex": patient.biological_sex,
            "medical_record_number": patient.medical_record_number,
        },
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "provider": provider,
        "issue_summary": narrative,
        "issue_points": points,
        "conditions": conditions,
        "documents": documents,
        "lab_results": lab_rows,
        "disclaimer": "Decision support only — generated from the patient's record and uploaded reports. "
                      "Values read from PDFs can be wrong: check them against the report. The diagnosis is yours.",
    }


_NUMBER = re.compile(r"\d+(?:\.\d+)?")


def _ai_narrative(db: Session, user: User, patient: Patient, points: list[dict], conditions: list[dict], who: str) -> str | None:
    """A written summary from the AI engine, or None to keep the rule-based one. A number that is not in the facts discards it."""
    if not points:
        return None
    facts = "\n".join(f"- {p['text']}" for p in points)
    conds = "\n".join(f"- {c['name']}: {'; '.join(c['evidence'])}" for c in conditions)
    material = f"<facts>\nPatient: {who or 'adult'}\n{facts}\n\nPossible conditions:\n{conds or 'none'}\n</facts>"
    got = service.ask(
        db, feature="reports", user=user, patient=patient, system=tasks.REPORT_INSTRUCTIONS, answer_type=tasks.ReportSummary, text=material,
    )
    summary = got.value.summary.strip() if got.value else ""
    return summary if summary and set(_NUMBER.findall(summary)) <= set(_NUMBER.findall(material)) else None


def patient_report_brief(db: Session, patient: Patient) -> list[dict]:
    """The patient's own uploaded reports with the values read from them (for the chat assistant)."""
    sex = patient.biological_sex if patient.biological_sex in ("male", "female") else None
    out = []
    for d in (
        db.query(MedicalDocument)
        .filter(MedicalDocument.patient_id == patient.id)
        .order_by(desc(MedicalDocument.created_at))
        .limit(5)
        .all()
    ):
        ext = extract_document(db, d, sex)
        out.append({"title": d.title, "date": (d.report_date or d.created_at.date()).isoformat(), "status": ext.status, "findings": ext.findings or []})
    db.commit()
    return out
