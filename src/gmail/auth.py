"""Google OAuth 2.0 authentication and credential management for Gmail."""

from pathlib import Path
from typing import Tuple

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

from src.config import get_config

# Scopes: read emails + send replies (only on explicit user confirmation)
SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.send",
]


class GmailAuthError(Exception):
    """Raised when Gmail OAuth configuration or authentication fails."""


def get_auth_status() -> Tuple[bool, str]:
    """Return (is_authenticated, status_message) without exposing secrets."""
    cfg = get_config()
    if not cfg.gmail_credentials_path.exists():
        return (
            False,
            f"Missing OAuth client file at {cfg.gmail_credentials_path}. "
            "Place your Google Cloud Desktop OAuth credentials.json there.",
        )

    if not cfg.gmail_token_path.exists():
        return False, "Not authorized yet. Click 'Connect Gmail Account' to sign in."

    try:
        creds = Credentials.from_authorized_user_file(str(cfg.gmail_token_path), SCOPES)
        if creds and creds.valid:
            return True, "Connected to Gmail (OAuth 2.0 token valid)."
        if creds and creds.expired and creds.refresh_token:
            return True, "Connected to Gmail (token will auto-refresh on next sync)."
        return False, "Saved token is invalid or expired. Please reconnect Gmail."
    except Exception as exc:
        return False, f"Could not read saved Gmail token: {exc}"


def get_gmail_credentials(interactive: bool = False) -> Credentials:
    """Load valid Gmail OAuth 2.0 credentials, refreshing or running local OAuth flow if allowed."""
    cfg = get_config()
    creds: Credentials | None = None

    if cfg.gmail_token_path.exists():
        creds = Credentials.from_authorized_user_file(str(cfg.gmail_token_path), SCOPES)

    if creds and creds.valid:
        return creds

    if creds and creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
            _save_token(creds, cfg.gmail_token_path)
            return creds
        except Exception as exc:
            if not interactive:
                raise GmailAuthError(f"Failed to refresh Gmail token: {exc}") from exc

    if not interactive:
        raise GmailAuthError(
            "Gmail is not authorized. Please authorize your account in Settings."
        )

    if not cfg.gmail_credentials_path.exists():
        raise GmailAuthError(
            f"OAuth credentials file not found at: {cfg.gmail_credentials_path}"
        )

    try:
        flow = InstalledAppFlow.from_client_secrets_file(
            str(cfg.gmail_credentials_path), SCOPES
        )
        creds = flow.run_local_server(port=0, prompt="consent")
        _save_token(creds, cfg.gmail_token_path)
        return creds
    except Exception as exc:
        raise GmailAuthError(f"Google OAuth authorization failed: {exc}") from exc


def _save_token(creds: Credentials, token_path: Path) -> None:
    """Persist OAuth token JSON securely to disk."""
    token_path.parent.mkdir(parents=True, exist_ok=True)
    token_path.write_text(creds.to_json(), encoding="utf-8")


def disconnect_gmail() -> None:
    """Remove local OAuth token without touching credentials.json."""
    cfg = get_config()
    if cfg.gmail_token_path.exists():
        cfg.gmail_token_path.unlink()


def build_gmail_service(interactive: bool = False):
    """Build and return an authenticated Gmail API service resource."""
    creds = get_gmail_credentials(interactive=interactive)
    return build("gmail", "v1", credentials=creds, cache_discovery=False)
