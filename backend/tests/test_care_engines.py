"""Unit tests for the Care Loop engines. Pure functions: no database, no network, no LLM."""
from datetime import date, timedelta
from types import SimpleNamespace

import pytest

from app.care import instructions, pulse, radar, side_effects
from app.care.interactions import check_new_medicine
from app.care.language import hear_check_in, hear_instructions

# ---------------- Hearing how a medicine will be taken ----------------


@pytest.mark.parametrize(
    "said, slots, food, days",
    [
        ("One tablet every morning after breakfast for 30 days", ["morning"], ["after_food"], 30),
        ("I take it at night before food", ["night"], ["before_food"], None),
        ("morning and night after meals, two weeks", ["morning", "night"], ["after_food"], 14),
        ("on an empty stomach in the morning for one month", ["morning"], ["empty_stomach"], 30),
        ("தினமும் காலையில் சாப்பிட்ட பிறகு ஒரு மாத்திரை, முப்பது நாட்கள்", ["morning"], ["after_food"], 30),
        ("காலை இரவு இரண்டு வேளை சாப்பிடுவதற்கு முன் ஐந்து நாட்களுக்கு", ["morning", "night"], ["before_food"], 5),
        ("ராத்திரி வெறும் வயிற்றில்", ["night"], ["empty_stomach"], None),
        ("रोज़ सुबह खाने के बाद एक गोली, तीस दिन तक", ["morning"], ["after_food"], 30),
        ("सुबह और रात को खाना खाने से पहले सात दिन", ["morning", "night"], ["before_food"], 7),
        ("kaalaila saptutu oru maathirai, muppadhu naal", ["morning"], ["after_food"], 30),
        ("subah khane ke baad ek goli tees din", ["morning"], ["after_food"], 30),
    ],
)
def test_hears_instructions_in_three_languages(said, slots, food, days):
    heard = hear_instructions(said)
    assert heard["slots"] == slots
    assert heard["food"] == food
    assert heard["duration_days"] == days
    for s in heard["spans"]:
        assert heard["text"][s["start"]: s["end"]] == s["text"] != ""


def test_per_day_is_not_a_one_day_course():
    assert hear_instructions("ஒரு நாளைக்கு இரண்டு முறை")["duration_days"] is None
    assert hear_instructions("ஒரு நாளைக்கு இரண்டு முறை")["times_per_day"] == 2
    assert hear_instructions("दिन में दो बार")["times_per_day"] == 2


@pytest.mark.parametrize(
    "said, dangers",
    [
        ("If I forget one I will take two tablets next time", ["double"]),
        ("I will stop when I feel better", ["stop"]),
        ("மறந்தால் அடுத்த முறை ரெண்டு மாத்திரை போடுவேன்", ["double"]),
        ("சரியானதும் நிறுத்திடுவேன்", ["stop"]),
        ("भूल गया तो दो गोली एक साथ लूँगा", ["double"]),
        ("ठीक लगने पर बंद कर दूँगा", ["stop"]),
        ("If I forget I will not take two", []),
        ("I will not stop even if I feel better", []),
        ("மறந்தாலும் ரெண்டு மாத்திரை போட மாட்டேன்", []),
    ],
)
def test_notices_dangerous_plans_but_respects_negation(said, dangers):
    assert hear_instructions(said)["dangers"] == dangers


# ---------------- The prescription line, and what was said about it ----------------


def _item(**kw):
    base = dict(medication_name="Amlodipine (DEMO)", frequency="Once daily", food_timing="after_food", duration_days=30)
    return SimpleNamespace(**{**base, **kw})


def test_compare_judges_only_what_was_said():
    expected = instructions.expected_from(_item(), ["morning"])
    assert set(expected) == {"purpose", "timing", "food", "duration", "missed_dose", "stopping"}

    partial = instructions.compare(expected, hear_instructions("at night after dinner"))
    assert partial["timing"]["ok"] is False
    assert partial["food"]["ok"] is True
    assert "duration" not in partial

    both = instructions.compare(expected, hear_instructions("before food or after food, not sure"))
    assert "food" not in both  # contradictory words are asked about, not judged


def test_as_needed_medicine_is_not_quizzed_on_schedule():
    expected = instructions.expected_from(_item(medication_name="Paracetamol", frequency="As needed"), ["morning"])
    assert set(expected) == {"purpose", "food"}


def test_instruction_sentence_is_complete():
    assert instructions.instruction_sentence(_item(), ["morning"]) == (
        "Amlodipine is there to control blood pressure. Take Amlodipine once a day: morning. "
        "Take Amlodipine after food. Your doctor wrote 30 days of Amlodipine. Take it for the full time."
    )


# ---------------- Check-in by voice or text ----------------


def test_check_in_parses_three_languages():
    en = hear_check_in("Since yesterday I feel very dizzy, 6 out of 10, no fever")
    assert [s["key"] for s in en["symptoms"]] == ["dizziness"]
    assert (en["severity"], en["onset_days_ago"]) == (6, 1)

    ta = hear_check_in("மூன்று நாட்களாக காய்ச்சல், 101.5 டிகிரி, லேசான இருமல்")
    assert [s["key"] for s in ta["symptoms"]] == ["fever", "cough"]
    assert (ta["onset_days_ago"], ta["temperature_c"], ta["severity"]) == (3, 38.6, 3)

    hi = hear_check_in("कल से बहुत चक्कर आ रहा है, बुखार नहीं है")
    assert [s["key"] for s in hi["symptoms"]] == ["dizziness"]
    assert (hi["severity"], hi["onset_days_ago"]) == (7, 1)

    assert hear_check_in("காய்ச்சல் இல்லை, தலைவலி மட்டும்")["symptoms"][0]["key"] == "headache"
    assert hear_check_in("hello there")["symptoms"] == []


# ---------------- Prescribing check ----------------


def test_prescribing_checks():
    allergy = check_new_medicine("Amoxicillin", "500 mg", [], ["Penicillin"])
    assert allergy[0]["severity"] == "stop"
    assert check_new_medicine("Simvastatin", "40 mg", ["Amlodipine (DEMO)"], [])[0]["severity"] == "avoid"
    assert check_new_medicine("Simvastatin", "20 mg", ["Amlodipine (DEMO)"], [])[0]["severity"] == "caution"
    assert check_new_medicine("Dolo 650", "650 mg", ["Paracetamol"], [])[0]["kind"] == "duplicate"
    assert check_new_medicine("Cetirizine", "10 mg", ["Amlodipine"], ["Penicillin"]) == []


# ---------------- Side-effect detective ----------------


def _sym(text, onset, **kw):
    return {"id": text, "text": text, "onset": onset, "severity": 5, "status": "open", **kw}


def test_side_effect_link_depends_on_order_and_listing():
    start = date(2026, 12, 12)
    med = {"id": "m1", "name": "Amlodipine (DEMO)", "start": start, "side_effects": "Ankle swelling, dizziness"}

    link = side_effects.find_links([med], [_sym("தலைச்சுற்றல்", start + timedelta(days=5))])[0]
    assert (link["symptom_key"], link["days_after_start"]) == ("dizziness", 5)
    assert link["listed_by"] == ["doctor", "label"]
    assert (link["naranjo"]["score"], link["naranjo"]["band"]) == (3, "possible")
    assert len(link["naranjo"]["items"]) == 10

    before = [_sym("Dizziness", start - timedelta(days=3)), _sym("Dizziness", start + timedelta(days=2))]
    assert side_effects.find_links([med], before) == []  # it was there before the medicine
    assert side_effects.find_links([med], [_sym("Cough", start + timedelta(days=2))]) == []  # not a listed effect


# ---------------- Community radar ----------------


def test_radar_flags_rises_and_hides_small_counts():
    today = date(2026, 12, 19)
    steady = {today - timedelta(days=d): 2 for d in range(35)}
    assert radar.assess(steady, today)["status"] == "usual"
    rising = {**steady, **{today - timedelta(days=d): 8 for d in range(6)}}
    out = radar.assess(rising, today)
    assert out["status"] == "rising" and out["ratio"] > 3
    tiny = radar.assess({today: 4}, today)
    assert tiny["status"] == "hidden" and tiny["current"] is None and set(tiny["weeks"]) == {None}


def test_pulse_explains_every_point():
    out = pulse.score([{"code": "silent", "params": {}}, {"code": "open_urgent", "params": {}}])
    assert out["band"] == "today"
    assert [r["code"] for r in out["reasons"]] == ["open_urgent", "silent"]
    assert out["score"] == sum(r["points"] for r in out["reasons"])
    assert pulse.score([])["band"] == "steady"


def test_a_dangerous_plan_is_highlighted_as_whole_words():
    heard = hear_instructions("ராத்திரி சாப்பிடுவதற்கு முன், சரியானதும் நிறுத்திடுவேன்")
    spans = [s["text"] for s in heard["spans"] if s["topic"] == "danger"]
    assert spans == ["சரியானதும் நிறுத்திடுவேன்"]
    assert not [s for s in hear_instructions("I will not stop when I feel better")["spans"] if s["topic"] == "danger"]
