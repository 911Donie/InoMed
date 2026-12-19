"""Community radar: spots an unusual rise of an illness in a district without exposing any patient.

Method: the last 7 days are compared with the four weeks before them. A rise is flagged when the count is above
the mean plus three standard deviations (never less than the Poisson spread) and at least half as large again.
Counts below MIN_CELL are hidden, so a single patient can never be picked out of a small district.
"""
from datetime import date, timedelta
import math

MIN_CELL = 5

SYNDROMES = {
    "fever": {"symptoms": {"fever"}, "guide": "dengue"},
    "stomach": {"symptoms": {"diarrhoea", "vomiting"}, "guide": "typhoid"},
    "respiratory": {"symptoms": {"cough", "sore_throat", "breathlessness", "runny_nose"}, "guide": "common-cold"},
}


def syndromes_of(symptom_keys) -> list[str]:
    return [name for name, spec in SYNDROMES.items() if spec["symptoms"] & set(symptom_keys)]


def assess(daily: dict[date, int], today: date) -> dict:
    def total(first: int, last: int) -> int:
        return sum(daily.get(today - timedelta(days=d), 0) for d in range(first, last))

    current = total(0, 7)
    weeks = [total(7 * w, 7 * w + 7) for w in range(1, 5)]
    mean = sum(weeks) / 4
    sd = math.sqrt(sum((w - mean) ** 2 for w in weeks) / 3)
    threshold = mean + 3 * max(sd, math.sqrt(mean))
    hidden = current < MIN_CELL
    rising = not hidden and current > threshold and current >= 1.5 * mean
    return {
        "current": None if hidden else current,
        "weekly_usual": None if hidden else round(mean, 1),
        "threshold": None if hidden else round(threshold, 1),
        "ratio": round(current / mean, 1) if mean and not hidden else None,
        "status": "hidden" if hidden else "rising" if rising else "usual",
        "weeks": [w if w >= MIN_CELL else None for w in reversed(weeks)] + [None if hidden else current],
    }
