"""Life rehearsal: runs a draft prescription through the patient's own ordinary days before the doctor signs it.

It is a plain simulation, not a prediction. For every dose of the course it works out the time the instruction
points to in this patient's day, and asks: are they awake, is there a meal, are they at work, is it a fasting day,
is there tea or another medicine too close? The result is a count of doses that fit, and a reason for each that
does not. Only the time of day is ever suggested, only for medicines where the hour is flexible, and the doctor decides.
"""
from datetime import date, timedelta
import re

from pydantic import BaseModel, Field, field_validator, model_validator

from app.care.instructions import is_as_needed
from app.care.interactions import classes_of, display_drug

HORIZON_DAYS = 90
SLOTS = ("morning", "afternoon", "evening", "night")
MEAL_OF = {"morning": "breakfast", "afternoon": "lunch", "evening": "dinner", "night": "dinner"}
_WINDOW = {"morning": (240, 720), "afternoon": (720, 1020), "evening": (960, 1260), "night": (1140, 1500)}
FAST_FROM, FAST_TO = 300, 1110  # 5:00 to 18:30, a fixed stand-in for dawn and sunset
TEA_GAP, APART_GAP = 60, 240

# First and last expected day in India. The real dates depend on the moon, so the edges are generous.
RAMADAN = [
    (date(2027, 2, 8), date(2027, 3, 10)), (date(2028, 1, 27), date(2028, 2, 26)),
    (date(2029, 1, 15), date(2029, 2, 14)), (date(2030, 1, 5), date(2030, 2, 4)),
]

SOURCES = {
    "low_sugar": {"title": "Memorial Sloan Kettering: Glimepiride", "url": "https://www.mskcc.org/cancer-care/patient-education/medications/adult/glimepiride"},
    "tea": {"title": "NHS: How and when to take ferrous fumarate", "url": "https://www.nhs.uk/medicines/ferrous-fumarate/how-and-when-to-take-ferrous-fumarate/"},
    "apart": {"title": "Cleveland Clinic: Levothyroxine tablets", "url": "https://my.clevelandclinic.org/health/drugs/19628-levothyroxine-tablets"},
    "flexible": {"title": "TIME trial, Lancet 2022: evening and morning dosing compared", "url": "https://pubmed.ncbi.nlm.nih.gov/36240838/"},
}
# Lower is more serious and is shown first
RANK = {"fast_low_sugar": 0, "no_meal_low_sugar": 0, "apart": 1, "fast": 2, "no_meal": 2, "asleep": 2, "away": 2, "meal_elsewhere": 2, "tea": 3}

_TIME = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


def minutes(hhmm: str) -> int:
    return int(hhmm[:2]) * 60 + int(hhmm[3:])


def clock(m: int) -> str:
    return f"{m % 1440 // 60:02d}:{m % 60:02d}"


class Routine(BaseModel):
    wake: str
    sleep: str
    breakfast: str | None = None
    lunch: str | None = None
    dinner: str | None = None
    away_from: str | None = None
    away_to: str | None = None
    away_days: list[int] = Field(default_factory=list, max_length=7)  # Monday is 0
    can_take_away: bool = True
    tea: list[str] = Field(default_factory=list, max_length=6)
    fasts_ramadan: bool = False
    fast_days: list[int] = Field(default_factory=list, max_length=7)

    @field_validator("wake", "sleep", "breakfast", "lunch", "dinner", "away_from", "away_to")
    @classmethod
    def _one_time(cls, v: str | None) -> str | None:
        if v is not None and not _TIME.match(v):
            raise ValueError("Times must look like 07:30.")
        return v

    @field_validator("tea")
    @classmethod
    def _tea_times(cls, v: list[str]) -> list[str]:
        if any(not _TIME.match(t) for t in v):
            raise ValueError("Times must look like 07:30.")
        return sorted(set(v))

    @field_validator("away_days", "fast_days")
    @classmethod
    def _weekdays(cls, v: list[int]) -> list[int]:
        if any(d not in range(7) for d in v):
            raise ValueError("Weekdays run from 0 (Monday) to 6 (Sunday).")
        return sorted(set(v))

    @model_validator(mode="after")
    def _makes_sense(self):
        if bool(self.away_from) != bool(self.away_to):
            raise ValueError("Give both the time you leave and the time you return.")
        if self.wake == self.sleep:
            raise ValueError("Waking and sleeping times cannot be the same.")
        return self


def _inside(t: int, start: str, end: str) -> bool:
    t, a, b = t % 1440, minutes(start), minutes(end)
    return a <= t < b if a < b else t >= a or t < b


def is_fast(r: Routine, day: date) -> str | None:
    if r.fasts_ramadan and any(a <= day <= b for a, b in RAMADAN):
        return "ramadan"
    return "weekly" if day.weekday() in r.fast_days else None


def dose_time(r: Routine, slot: str, food: str | None) -> tuple[int | None, str | None]:
    """(minute of the day, problem): when this patient would reach for the tablet if they follow the instruction."""
    if food and food != "any":
        meal = getattr(r, MEAL_OF[slot])
        if meal is None:
            return None, "no_meal"
        at = minutes(meal)
        lo, hi = _WINDOW[slot]
        elsewhere = not (lo <= at <= hi or lo <= at + 1440 <= hi)
        return at + {"before_food": -30, "empty_stomach": -30, "with_food": 0}.get(food, 15), "meal_elsewhere" if elsewhere else None
    if slot == "morning":
        wake = minutes(r.wake)
        return (wake + 30 if 240 <= wake <= 660 else 480), None
    if slot == "afternoon":
        return (minutes(r.lunch) if r.lunch and 720 <= minutes(r.lunch) <= 1020 else 810), None
    if slot == "evening":
        return 1110, None
    bed = minutes(r.sleep)
    return (bed - 30 if bed >= 1200 or bed <= 120 else 1290) % 1440, None


def _problems(r: Routine, med: dict, slot: str, day: date, others: list[tuple[str, set[str], int]]) -> list[dict]:
    """Everything that gets in the way of one dose on one day."""
    at, problem = dose_time(r, slot, med["food_timing"])
    classes = med["classes"]
    risky = "lowers_sugar_without_food" in classes
    out: list[dict] = []
    if problem == "no_meal":
        out.append({"code": "no_meal_low_sugar" if risky else "no_meal", "params": {"meal": MEAL_OF[slot], "slot": slot}})
    elif problem:
        out.append({"code": problem, "params": {"meal": MEAL_OF[slot], "slot": slot, "time": getattr(r, MEAL_OF[slot])}})
    fast = is_fast(r, day)
    if fast:
        needs_food = med["food_timing"] not in (None, "any")
        in_fast = at is None or FAST_FROM <= at % 1440 < FAST_TO
        if risky:
            out.append({"code": "fast_low_sugar", "params": {"fast": fast, "slot": slot}})
        elif in_fast and (fast == "ramadan" or needs_food):
            out.append({"code": "fast", "params": {"fast": fast, "slot": slot}})
    if at is None:
        return out
    if _inside(at, r.sleep, r.wake):
        out.append({"code": "asleep", "params": {"slot": slot, "time": clock(at)}})
    if r.away_from and not r.can_take_away and day.weekday() in r.away_days and _inside(at, r.away_from, r.away_to):
        out.append({"code": "away", "params": {"slot": slot, "time": clock(at)}})
    if "iron" in classes:
        near = next((t for t in r.tea if abs(minutes(t) - at % 1440) < TEA_GAP), None)
        if near:
            out.append({"code": "tea", "params": {"slot": slot, "time": clock(at), "tea": near}})
    for name, theirs, when in others:
        pair = ("thyroid" in classes and theirs & {"iron", "calcium"}) or (classes & {"iron", "calcium"} and "thyroid" in theirs)
        gap = abs(at - when) % 1440
        if pair and min(gap, 1440 - gap) < APART_GAP:
            out.append({"code": "apart", "params": {"slot": slot, "other": name}})
    return out


def _prepare(med: dict) -> dict:
    return {**med, "drug": display_drug(med["medication_name"]), "classes": classes_of(med["medication_name"])}


def _other_times(r: Routine, meds: list[dict]) -> list[tuple[str, set[str], int]]:
    out = []
    for m in meds:
        for slot in m["slots"]:
            at, _ = dose_time(r, slot, m["food_timing"])
            if at is not None:
                out.append((m["drug"], m["classes"], at))
    return out


def run_one(r: Routine, med: dict, others: list[dict], start: date) -> dict:
    """Plays every day of one medicine. `med` and `others` come from _prepare()."""
    length = min(med["duration_days"], HORIZON_DAYS)
    around = _other_times(r, others)
    days, found, fit = [], {}, 0
    for offset in range(length):
        day = start + timedelta(days=offset)
        codes: set[str] = set()
        day_fit = 0
        for slot in med["slots"]:
            problems = _problems(r, med, slot, day, around)
            day_fit += not problems
            for p in problems:
                key = (p["code"], p["params"]["slot"], p["params"].get("fast"), p["params"].get("other"))
                hit = found.setdefault(key, {**p, "doses": 0, "first_day": offset + 1, "first_date": day.isoformat()})
                hit["doses"] += 1
                codes.add(p["code"])
        fit += day_fit
        days.append({"date": day.isoformat(), "fit": day_fit, "doses": len(med["slots"]), "codes": sorted(codes), "fast": is_fast(r, day)})
    findings = sorted(found.values(), key=lambda f: (RANK[f["code"]], -f["doses"], f["first_day"]))
    for f in findings:
        source = "low_sugar" if "low_sugar" in f["code"] else f["code"]
        f["source"] = SOURCES.get(source)
        f["serious"] = RANK[f["code"]] <= 1
    return {"fit": fit, "doses": length * len(med["slots"]), "days": days, "findings": findings}


def time_is_flexible(classes: set[str]) -> bool:
    """Only medicines where moving the hour is ordinary practice. Everything else is left to the doctor."""
    return bool(classes & {"antihypertensive", "iron"}) and "diuretic" not in classes


def better_time(r: Routine, med: dict, others: list[dict], start: date, now: dict) -> dict | None:
    """The best other time of day with the same medicine, dose, number of doses and food rule."""
    if not time_is_flexible(med["classes"]) or now["fit"] == now["doses"]:
        return None
    n = len(med["slots"])
    choices = [(s,) for s in SLOTS] if n == 1 else [("morning", "evening"), ("morning", "night")] if n == 2 else []
    best = None
    for slots in choices:
        if list(slots) == med["slots"]:
            continue
        trial = run_one(r, {**med, "slots": list(slots)}, others, start)
        if trial["fit"] > (best["fit"] if best else now["fit"]):
            best = {"timing_slots": list(slots), "fit": trial["fit"], "doses": trial["doses"]}
    if best:
        best["source"] = SOURCES["flexible"] if "antihypertensive" in med["classes"] else None
    return best


def rehearse(r: Routine, drafts: list[dict], active: list[dict], start: date) -> dict:
    """drafts and active: {medication_name, frequency, slots, food_timing, duration_days}"""
    drafts = [_prepare(d) for d in drafts]
    names = {d["drug"].lower() for d in drafts}
    active = [a for a in map(_prepare, active) if a["drug"].lower() not in names and not is_as_needed(a["frequency"])]
    results, typical = [], []
    for i, med in enumerate(drafts):
        if is_as_needed(med["frequency"]):
            results.append({"medicine": med["drug"], "slots": [], "as_needed": True, "fit": 0, "doses": 0, "days": [], "findings": [], "suggestion": None, "time_flexible": False})
            continue
        others = active + [d for j, d in enumerate(drafts) if j != i and not is_as_needed(d["frequency"])]
        result = run_one(r, med, others, start)
        results.append({
            "medicine": med["drug"], "slots": med["slots"], "as_needed": False, **result,
            "suggestion": better_time(r, med, others, start, result), "time_flexible": time_is_flexible(med["classes"]),
        })
    for med, is_draft in [(d, True) for d in drafts if not is_as_needed(d["frequency"])] + [(a, False) for a in active]:
        for slot in med["slots"]:
            at, _ = dose_time(r, slot, med["food_timing"])
            typical.append({"medicine": med["drug"], "slot": slot, "time": clock(at) if at is not None else None, "draft": is_draft})
    return {"routine": r.model_dump(), "start": start.isoformat(), "medicines": results, "typical_day": typical}


def compare_with_reality(r: Routine, med: dict, others: list[dict], taken: set[tuple[date, str]], days: list[date]) -> dict:
    """Doses the rehearsal says would not fit, set against the doses the patient really ticked off."""
    med = _prepare(med)
    out = {"fit": {"doses": 0, "missed": 0}, "no_fit": {"doses": 0, "missed": 0}}
    if is_as_needed(med["frequency"]):
        return out
    around = _other_times(r, [_prepare(o) for o in others])
    for day in days:
        for slot in med["slots"]:
            bucket = out["no_fit" if _problems(r, med, slot, day, around) else "fit"]
            bucket["doses"] += 1
            bucket["missed"] += (day, slot) not in taken
    return out
