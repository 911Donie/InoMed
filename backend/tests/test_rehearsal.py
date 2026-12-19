from datetime import date

import pytest

from app.care import explain, strip, teachback
from app.care.rehearsal import Routine, rehearse
from tests.conftest import auth_headers

API = "/api/v1"
MONDAY = date(2026, 12, 21)
COOK = Routine(wake="04:15", sleep="21:30", breakfast="10:30", lunch="14:30", dinner="19:30", away_from="04:40", away_to="14:00", away_days=[0, 1, 2, 3, 4, 5], can_take_away=False, tea=["16:30"])


def med(name, slots, food="any", days=30, frequency="Once daily"):
    return {"medication_name": name, "frequency": frequency, "slots": slots, "food_timing": food, "duration_days": days}


def run(r, *drafts, active=(), start=MONDAY):
    return rehearse(r, list(drafts), list(active), start)["medicines"][0]


def codes(result):
    return [f["code"] for f in result["findings"]]


def test_work_days_clash_and_a_better_time_is_found():
    got = run(COOK, med("Telmisartan", ["morning"]))
    assert codes(got) == ["away"] and got["fit"] == 4 and got["doses"] == 30  # only the four Sundays fit
    assert got["suggestion"]["fit"] == 30 and got["suggestion"]["timing_slots"] != ["morning"]


@pytest.mark.parametrize("name", ["Glimepiride", "Warfarin", "Levothyroxine", "Hydrochlorothiazide", "Telmisartan + Hydrochlorothiazide", "Insulin glargine", "Prednisolone"])
def test_time_is_never_suggested_where_it_is_not_known_to_be_flexible(name):
    got = run(COOK, med(name, ["morning"]))
    assert got["fit"] < got["doses"] and got["suggestion"] is None


def test_suggestion_keeps_the_number_of_doses_and_food_rule():
    got = run(COOK, med("Metoprolol", ["morning", "afternoon"], "after_food", frequency="Twice daily"))
    assert got["suggestion"] is None or len(got["suggestion"]["timing_slots"]) == 2


def test_skipped_meal_is_serious_for_a_sugar_lowering_tablet_only():
    r = Routine(wake="06:00", sleep="22:00", lunch="13:00", dinner="20:00")
    risky, plain = run(r, med("Glimepiride", ["morning"], "before_food")), run(r, med("Amlodipine", ["morning"], "after_food"))
    assert codes(risky) == ["no_meal_low_sugar"] and risky["findings"][0]["serious"] and risky["findings"][0]["source"]
    assert codes(plain) == ["no_meal"] and not plain["findings"][0]["serious"]


def test_ramadan_begins_inside_a_long_course():
    r = Routine(wake="06:00", sleep="22:00", breakfast="08:00", lunch="13:00", dinner="20:00", fasts_ramadan=True)
    got = run(r, med("Metformin", ["morning"], "after_food", days=60))
    f = got["findings"][0]
    assert f["code"] == "fast" and f["first_date"] == "2027-02-08" and got["fit"] == 49


def test_tea_and_medicines_that_need_a_gap():
    r = Routine(wake="06:00", sleep="23:00", breakfast="08:00", lunch="13:30", dinner="20:30", tea=["21:00"])
    iron = run(r, med("Ferrous Ascorbate", ["night"], "after_food"))
    assert codes(iron) == ["tea"] and iron["suggestion"]["timing_slots"] != ["night"]
    thyroid = run(r, med("Levothyroxine", ["morning"], "empty_stomach"), active=[med("Ferrous Ascorbate", ["morning"], "after_food")])
    assert "apart" in codes(thyroid)


def test_sleep_across_midnight_and_as_needed():
    night_guard = Routine(wake="15:00", sleep="07:30", lunch="16:00", dinner="20:00")
    assert codes(run(night_guard, med("Telmisartan", ["morning"]))) == ["asleep"]
    assert run(night_guard, med("Paracetamol", ["morning"], frequency="As needed"))["as_needed"]


@pytest.mark.parametrize("bad", [{"wake": "25:00"}, {"away_from": "08:00"}, {"tea": ["7am"]}, {"fast_days": [7]}, {"sleep": "06:00"}])
def test_impossible_days_are_refused(bad):
    with pytest.raises(ValueError):
        Routine(**{"wake": "06:00", "sleep": "22:00", **bad})


# ---------------------------------------------------------------- practising the explanation


class Item:
    medication_name, dosage, frequency, duration_days, food_timing, timing_slots = "Telmisartan", "40 mg", "Once daily", 30, "any", ["morning"]


def test_explanation_check():
    expected = teachback.expected_from(Item, ["morning"])
    thin = explain.check(expected, "Take one tablet BD for your hypertension")
    assert thin["topics"]["timing"] in ("missing", "wrong") and thin["topics"]["missed_dose"] == "missing"
    assert {"BD", "hypertension"} <= set(thin["hard_words"])
    full = explain.check(expected, "This is for your blood pressure. Take one every morning for 30 days. If you forget one, do not take two. Keep taking it even when you feel better.")
    assert set(full["topics"].values()) == {"covered"} and full["hard_words"] == []
    wrong = explain.check(expected, "Take it every night for 30 days")
    assert wrong["topics"]["timing"] == "wrong"


def test_simulated_patient_speaks_three_languages_without_ai():
    checked = explain.check(teachback.expected_from(Item, ["morning"]), "Take it every morning for blood pressure")
    said = explain.simulated_reply(checked, "Telmisartan", [{"code": "away"}])
    assert "at work" in said["en"] and "two" in said["en"] and "வேலை" in said["ta"] and "काम" in said["hi"]


# ---------------------------------------------------------------- strip check

AMLO = [{"name": "Amlodipine (DEMO)", "dosage": "5 mg"}]


def judge(**kw):
    base = {"name": "Amlong 5", "ingredients": [], "strength": "5 mg", "expiry": None, "medicines": AMLO, "allergies": [], "remedies": [], "today": date(2026, 12, 19)}
    return strip.judge(**{**base, **kw})["verdict"]


def test_strip_verdicts():
    assert judge() == "match"
    assert judge(name="Amlodipine 5 mg") == "match"
    assert judge(strength="10 mg") == "other_strength"
    assert judge(expiry=(12, 2026)) == "match" and judge(expiry=(11, 2026)) == "expired"
    assert judge(name="Glycomet") == "not_yours"
    assert judge(name="x", ingredients=["Amlodipine Besylate IP", "Atenolol IP"]) == "extra_ingredient"
    assert judge(name="Augmentin", allergies=["Penicillin"]) == "allergy"


def test_strip_is_only_called_right_when_the_strength_was_compared():
    assert judge(strength=None) == "match"  # the 5 in Amlong 5
    assert judge(name="Amlong 10", strength=None) == "other_strength"
    assert judge(name="Amlong", strength=None) == "strength_unknown"
    assert judge(name="Amlong", strength="10") == "other_strength"
    assert judge(name="Amlong", strength="5 mg", medicines=[{"name": "Amlodipine", "dosage": "1 tablet"}]) == "strength_unknown"
    thyroid = [{"name": "Levothyroxine", "dosage": "50 mcg"}]
    assert judge(name="Thyronorm 50", strength=None, medicines=thyroid) == "match"
    assert judge(name="Thyronorm 75", strength=None, medicines=thyroid) == "other_strength"


def test_letters_after_a_brand_mean_there_may_be_more_inside():
    telma = [{"name": "Telmisartan", "dosage": "40 mg"}]
    assert judge(name="Telma 40", strength=None, medicines=telma) == "match"
    assert judge(name="Telma AM", strength="40 mg", medicines=telma) == "may_hold_more"
    assert judge(name="Telma-H 40mg tablets", strength=None, medicines=telma) == "may_hold_more"
    assert judge(name="Telma 40 mg tablets IP", strength=None, medicines=telma) == "match"


# ---------------------------------------------------------------- endpoints


def _pid(client, doctor, name):
    return next(p["patient_id"] for p in client.get(f"{API}/doctors/me/care-pulse", headers=doctor).json() if name in p["name"])


def test_doctor_rehearses_a_draft_and_outsiders_cannot(client):
    doctor = auth_headers(client, "doctor.verified@unifiedcare.example")
    pid = _pid(client, doctor, "Ananya")
    body = {"items": [{"medication_name": "Telmisartan", "dosage": "40 mg", "frequency": "Once daily", "duration_days": 30, "timing_slots": ["morning"]}]}
    r = client.post(f"{API}/patients/{pid}/rehearsal", json=body, headers=doctor).json()
    m = r["run"]["medicines"][0]
    assert m["fit"] < 8 and m["suggestion"]["fit"] == 30
    for who, code in (("patient2.demo", 403), ("doctor.unverified", 403), ("admin.demo", 403)):
        assert client.post(f"{API}/patients/{pid}/rehearsal", json=body, headers=auth_headers(client, f"{who}@unifiedcare.example")).status_code == code


def test_patient_saves_a_day_and_the_doctor_is_told_once(client):
    h = auth_headers(client, "ravi.demo@unifiedcare.example")
    day = client.get(f"{API}/routine/me", headers=h).json()["routine"]["day"]
    saved = client.put(f"{API}/routine/me", json={**day, "wake": "05:30"}, headers=h).json()
    assert saved["routine"]["day"]["wake"] == "05:30" and saved["doctors_notified"] == 0
    assert client.put(f"{API}/routine/me", json={**day, "wake": "nope"}, headers=h).status_code == 422
    lak = auth_headers(client, "lakshmi.demo@unifiedcare.example")
    before = client.get(f"{API}/routine/me", headers=lak).json()["routine"]["day"]
    assert client.put(f"{API}/routine/me", json={**before, "breakfast": "08:00", "fast_days": []}, headers=lak).json()["doctors_notified"] == 0
    assert client.put(f"{API}/routine/me", json=before, headers=lak).json()["doctors_notified"] >= 1
    assert client.put(f"{API}/routine/me", json=before, headers=lak).json()["doctors_notified"] == 0


def test_review_compares_with_dose_logs(client):
    doctor = auth_headers(client, "doctor.verified@unifiedcare.example")
    r = client.get(f"{API}/doctors/me/rehearsal-review", headers=doctor).json()
    assert r["includes_demo_data"] and r["total"]["no_fit"]["missed"] <= r["total"]["no_fit"]["doses"]
    assert r["total"]["fit"]["doses"] > 0


def test_describing_a_day_without_ai_says_so(client):
    h = auth_headers(client, "patient.demo@unifiedcare.example")
    assert client.post(f"{API}/routine/me/describe", json={"text": "I wake up at five and leave at six"}, headers=h).json() == {"day": None, "why": "off"}
