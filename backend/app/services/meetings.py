"""Video meeting provisioning for teleconsultations (Google Meet).

Two modes:
1. Automatic — when GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET / GOOGLE_REFRESH_TOKEN are configured, a Google
   Calendar event with a Meet conference is created on GOOGLE_CALENDAR_ID and its Meet link is returned.
   The OAuth refresh token must belong to the clinic's Google account with the
   https://www.googleapis.com/auth/calendar.events scope.
2. Manual — otherwise no link is generated; the doctor creates a meeting at meet.google.com/new and attaches it.
   Links are validated so only genuine Google Meet URLs can be stored.

Patient names and clinical details are never sent to Google: the event title is generic.
"""
from dataclasses import dataclass
from datetime import datetime
import logging
import re
import uuid

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)

MEET_LINK_RE = re.compile(r"^https://meet\.google\.com/[a-z]{3}-[a-z]{4}-[a-z]{3}(\?[\w=&.-]*)?$")


@dataclass
class MeetingResult:
    link: str | None
    provider: str | None  # "google_meet" | "google_meet_manual" | None (pending)


def is_valid_meet_link(link: str) -> bool:
    return bool(MEET_LINK_RE.match(link.strip()))


def google_meet_configured() -> bool:
    s = get_settings()
    return bool(s.GOOGLE_CLIENT_ID and s.GOOGLE_CLIENT_SECRET and s.GOOGLE_REFRESH_TOKEN)


def _google_access_token() -> str:
    s = get_settings()
    resp = httpx.post(
        "https://oauth2.googleapis.com/token",
        data={
            "client_id": s.GOOGLE_CLIENT_ID,
            "client_secret": s.GOOGLE_CLIENT_SECRET,
            "refresh_token": s.GOOGLE_REFRESH_TOKEN,
            "grant_type": "refresh_token",
        },
        timeout=10.0,
    )
    resp.raise_for_status()
    return resp.json()["access_token"]


def _create_google_meet(start: datetime, end: datetime) -> str | None:
    s = get_settings()
    token = _google_access_token()
    body = {
        "summary": "MediBridge teleconsultation",
        "description": "Secure follow-up consultation. Clinical details are kept inside MediBridge.",
        "start": {"dateTime": start.isoformat()},
        "end": {"dateTime": end.isoformat()},
        "conferenceData": {
            "createRequest": {
                "requestId": str(uuid.uuid4()),
                "conferenceSolutionKey": {"type": "hangoutsMeet"},
            }
        },
    }
    resp = httpx.post(
        f"https://www.googleapis.com/calendar/v3/calendars/{s.GOOGLE_CALENDAR_ID}/events",
        params={"conferenceDataVersion": 1},
        headers={"Authorization": f"Bearer {token}"},
        json=body,
        timeout=12.0,
    )
    resp.raise_for_status()
    data = resp.json()
    if data.get("hangoutLink"):
        return data["hangoutLink"]
    for ep in data.get("conferenceData", {}).get("entryPoints", []):
        if ep.get("entryPointType") == "video":
            return ep.get("uri")
    return None


def provision_meeting(start: datetime, end: datetime, manual_link: str | None = None) -> MeetingResult:
    """Returns a Meet link for a teleconsultation, or a pending result the doctor can complete later."""
    if manual_link:
        if not is_valid_meet_link(manual_link):
            raise ValueError("Only Google Meet links of the form https://meet.google.com/abc-defg-hij are accepted.")
        return MeetingResult(link=manual_link.strip(), provider="google_meet_manual")

    if google_meet_configured():
        try:
            link = _create_google_meet(start, end)
            if link:
                return MeetingResult(link=link, provider="google_meet")
        except Exception:  # network / auth failure must not block booking
            logger.exception("Google Meet provisioning failed; falling back to manual link entry")

    return MeetingResult(link=None, provider=None)
