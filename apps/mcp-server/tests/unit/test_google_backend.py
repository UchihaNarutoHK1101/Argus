"""Google backend with a fake API service: nothing here talks to Google."""

import base64
from datetime import UTC, datetime
from email import message_from_bytes
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest
from google.auth.exceptions import RefreshError

from hireagent_mcp.backends import google
from hireagent_mcp.config import Settings

START = datetime(2027, 1, 4, 2, tzinfo=UTC)
END = datetime(2027, 1, 4, 3, tzinfo=UTC)
CANDIDATE = "someone.else@example.com"
TESTER = "tester@example.com"


@pytest.fixture
def service(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    fake = MagicMock()
    monkeypatch.setattr(google, "_service", lambda name, version: fake)
    monkeypatch.setattr(google.settings, "google_calendar_id", "primary")
    monkeypatch.setattr(google.settings, "google_recipient", TESTER)
    return fake


def _draft_to(service: MagicMock) -> Any:
    raw = service.users().drafts().create.call_args.kwargs["body"]["message"]["raw"]
    return message_from_bytes(base64.urlsafe_b64decode(raw))["To"]


def test_test_address_replaces_the_candidate(service: MagicMock) -> None:
    google.GoogleMail().deliver(CANDIDATE, "Mời phỏng vấn", "Chào bạn")
    assert _draft_to(service) == TESTER
    service.users().messages().send.assert_not_called()
    service.users().drafts().send.assert_not_called()

    google.GoogleCalendar().create_event("Phỏng vấn", START, END, CANDIDATE)
    sent = service.events().insert.call_args.kwargs
    assert sent["body"]["attendees"] == [{"email": TESTER}]
    assert sent["sendUpdates"] == "none"


def test_candidate_mode_uses_the_real_address(
    service: MagicMock, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(google.settings, "google_recipient", "candidate")
    google.GoogleMail().deliver(CANDIDATE, "Hi", "Body")
    assert _draft_to(service) == CANDIDATE


def test_no_recipient_means_no_draft(service: MagicMock, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(google.settings, "google_recipient", "")
    with pytest.raises(RuntimeError, match="GOOGLE_RECIPIENT"):
        google.GoogleMail().deliver(CANDIDATE, "Hi", "Body")
    service.users().drafts().create.assert_not_called()


def test_startup_check(tmp_path: Path) -> None:
    token = tmp_path / "token.json"
    with pytest.raises(RuntimeError, match="GOOGLE_RECIPIENT"):
        google.check_config(Settings(google_recipient="", google_credentials_json=str(token)))
    cfg = Settings(google_recipient=TESTER, google_credentials_json=str(token))
    with pytest.raises(RuntimeError, match="GOOGLE_CREDENTIALS_JSON"):
        google.check_config(cfg)
    token.write_text("{}")
    google.check_config(cfg)


def test_busy(service: MagicMock) -> None:
    query = service.freebusy().query.return_value.execute
    query.return_value = {
        "calendars": {
            "primary": {"busy": [{"start": "2027-01-04T02:00:00Z", "end": "2027-01-04T03:00:00Z"}]}
        }
    }
    assert google.GoogleCalendar().busy(START, END) == [(START, END)]

    # An unreadable calendar must not look like a free one.
    query.return_value = {
        "calendars": {"primary": {"errors": [{"reason": "notFound"}], "busy": []}}
    }
    with pytest.raises(RuntimeError, match="notFound"):
        google.GoogleCalendar().busy(START, END)


def test_expired_login_says_what_to_do(service: MagicMock) -> None:
    service.freebusy().query.return_value.execute.side_effect = RefreshError("invalid_grant")
    with pytest.raises(RuntimeError, match="google_login"):
        google.GoogleCalendar().busy(START, END)
