"""Google backends. Gmail only creates drafts; a person sends them from Gmail.

Needs GOOGLE_CREDENTIALS_JSON (the token file `python -m hireagent_mcp.google_login` writes)
and GOOGLE_RECIPIENT. Setup: docs/google.md.
"""

import base64
from datetime import datetime
from email.message import EmailMessage
from functools import cache
from pathlib import Path
from typing import Any

from hireagent_mcp.config import Settings, settings

SCOPES = [
    "https://www.googleapis.com/auth/calendar.events",
    "https://www.googleapis.com/auth/calendar.freebusy",
    "https://www.googleapis.com/auth/gmail.compose",
]
CANDIDATE = "candidate"
LOGIN_HINT = "run `python -m hireagent_mcp.google_login` again, then restart mcp-server"


def check_config(cfg: Settings) -> None:
    """Fail at startup, not at the first approved email."""
    if cfg.google_recipient != CANDIDATE and "@" not in cfg.google_recipient:
        raise RuntimeError(
            "MCP_BACKEND=google needs GOOGLE_RECIPIENT: your own test address, or "
            f"'{CANDIDATE}' to address real candidates"
        )
    if not Path(cfg.google_credentials_json).is_file():
        raise RuntimeError(
            f"GOOGLE_CREDENTIALS_JSON: no file at {cfg.google_credentials_json!r}; {LOGIN_HINT}"
        )


def recipient(candidate_email: str | None) -> str | None:
    """The configured test address instead of the candidate's, unless set to "candidate"."""
    if settings.google_recipient == CANDIDATE:
        return candidate_email
    if "@" not in settings.google_recipient:
        raise RuntimeError("GOOGLE_RECIPIENT is not set")
    return settings.google_recipient


def _execute(request: Any) -> Any:
    from google.auth.exceptions import RefreshError

    try:
        return request.execute()
    except RefreshError as exc:
        # An OAuth app in "Testing" gets tokens that stop working after 7 days.
        raise RuntimeError(f"Google login expired or was revoked: {LOGIN_HINT}") from exc


@cache
def _service(name: str, version: str) -> Any:
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    creds = Credentials.from_authorized_user_file(  # type: ignore[no-untyped-call]
        settings.google_credentials_json, SCOPES
    )
    return build(name, version, credentials=creds, cache_discovery=False)


class GoogleCalendar:
    def busy(self, start: datetime, end: datetime) -> list[tuple[datetime, datetime]]:
        body = {
            "timeMin": start.isoformat(),
            "timeMax": end.isoformat(),
            "items": [{"id": settings.google_calendar_id}],
        }
        res = _execute(_service("calendar", "v3").freebusy().query(body=body))
        cal = res["calendars"][settings.google_calendar_id]
        if cal.get("errors"):  # e.g. notFound, which also comes with an empty "busy"
            raise RuntimeError(f"cannot read calendar: {cal['errors'][0].get('reason')}")
        return [
            (datetime.fromisoformat(p["start"]), datetime.fromisoformat(p["end"]))
            for p in cal["busy"]
        ]

    def create_event(
        self, summary: str, start: datetime, end: datetime, attendee: str | None
    ) -> str:
        event: dict[str, Any] = {
            "summary": summary,
            "start": {"dateTime": start.isoformat(), "timeZone": settings.timezone},
            "end": {"dateTime": end.isoformat(), "timeZone": settings.timezone},
        }
        if to := recipient(attendee):
            event["attendees"] = [{"email": to}]
        created = _execute(
            _service("calendar", "v3")
            .events()
            .insert(calendarId=settings.google_calendar_id, body=event, sendUpdates="none")
        )
        return str(created["id"])

    def cancel_event(self, event_id: str) -> None:
        _execute(
            _service("calendar", "v3")
            .events()
            .delete(calendarId=settings.google_calendar_id, eventId=event_id, sendUpdates="none")
        )


class GoogleMail:
    def deliver(self, to: str | None, subject: str, body: str) -> tuple[str, str]:
        msg = EmailMessage()
        if address := recipient(to):
            msg["To"] = address
        msg["Subject"] = subject
        msg.set_content(body)
        raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
        draft = _execute(
            _service("gmail", "v1")
            .users()
            .drafts()
            .create(userId="me", body={"message": {"raw": raw}})
        )
        # Stays "approved": it is a Gmail draft until a person presses Send in Gmail.
        return str(draft["id"]), "approved"
