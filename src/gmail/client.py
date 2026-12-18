"""Gmail API client for fetching messages and sending user-confirmed replies."""

import base64
import time
from email.message import EmailMessage
from typing import Any

from googleapiclient.errors import HttpError

from src.gmail.auth import build_gmail_service
from src.gmail.parser import parse_gmail_message


class GmailClientError(Exception):
    """Raised when a Gmail API call fails."""


class GmailClient:
    """Wrapper around Gmail API v1 with rate-limit retries and safe parsing."""

    def __init__(self, interactive_auth: bool = False) -> None:
        self.service = build_gmail_service(interactive=interactive_auth)

    def fetch_recent_messages(
        self,
        max_results: int = 25,
        skip_ids: set[str] | None = None,
    ) -> list[dict[str, Any]]:
        """Fetch recent inbox messages, skipping already-stored Gmail message IDs."""
        skip_ids = skip_ids or set()
        try:
            response = self._execute_with_retry(
                lambda: self.service.users()
                .messages()
                .list(userId="me", labelIds=["INBOX"], maxResults=max_results)
                .execute()
            )
        except HttpError as exc:
            raise GmailClientError(f"Failed to list Gmail messages: {exc}") from exc

        message_refs = response.get("messages", []) or []
        parsed_messages: list[dict[str, Any]] = []

        for ref in message_refs:
            msg_id = ref.get("id")
            if not msg_id or msg_id in skip_ids:
                continue
            try:
                raw_msg = self._execute_with_retry(
                    lambda mid=msg_id: self.service.users()
                    .messages()
                    .get(userId="me", id=mid, format="full")
                    .execute()
                )
                parsed_messages.append(parse_gmail_message(raw_msg))
            except HttpError as exc:
                raise GmailClientError(
                    f"Failed to fetch Gmail message {msg_id}: {exc}"
                ) from exc

        return parsed_messages

    def send_reply(
        self,
        *,
        to_email: str,
        subject: str,
        body_text: str,
        thread_id: str,
    ) -> str:
        """Send an email reply via Gmail API. Must only be called after user confirmation."""
        if not to_email or not body_text.strip():
            raise GmailClientError("Recipient email and reply body are required.")

        reply_subject = subject if subject.lower().startswith("re:") else f"Re: {subject}"

        mime_msg = EmailMessage()
        mime_msg["To"] = to_email
        mime_msg["Subject"] = reply_subject
        mime_msg.set_content(body_text)

        raw_encoded = base64.urlsafe_b64encode(mime_msg.as_bytes()).decode("utf-8")
        payload = {"raw": raw_encoded, "threadId": thread_id}

        try:
            sent = self._execute_with_retry(
                lambda: self.service.users()
                .messages()
                .send(userId="me", body=payload)
                .execute()
            )
            return sent.get("id", "")
        except HttpError as exc:
            raise GmailClientError(f"Failed to send reply via Gmail: {exc}") from exc

    @staticmethod
    def _execute_with_retry(call, max_retries: int = 3):
        """Execute a Gmail API request with exponential backoff on rate limits."""
        delay = 1.0
        for attempt in range(max_retries):
            try:
                return call()
            except HttpError as exc:
                status = getattr(exc.resp, "status", None)
                if status in (429, 500, 502, 503, 504) and attempt < max_retries - 1:
                    time.sleep(delay)
                    delay *= 2
                    continue
                raise
