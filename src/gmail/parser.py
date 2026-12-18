"""Email MIME parsing, HTML sanitization, and metadata extraction."""

import base64
import re
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime, parseaddr
from typing import Any

from bs4 import BeautifulSoup


MAX_BODY_CHARS = 15000


def _decode_base64url(data: str) -> str:
    """Decode base64url-encoded Gmail payload data safely."""
    if not data:
        return ""
    padding = "=" * (-len(data) % 4)
    raw = base64.urlsafe_b64decode(data + padding)
    return raw.decode("utf-8", errors="replace")


def html_to_clean_text(html_content: str) -> str:
    """Convert HTML email content to clean, readable plain text."""
    if not html_content:
        return ""
    soup = BeautifulSoup(html_content, "html.parser")
    for tag in soup(["script", "style", "head", "meta", "noscript"]):
        tag.decompose()
    text = soup.get_text(separator="\n")
    return clean_text(text)


def clean_text(text: str) -> str:
    """Normalize whitespace and strip control characters from email text."""
    if not text:
        return ""
    # Remove null bytes and non-printable control chars except newline/tab
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text)
    # Collapse excessive blank lines
    lines = [line.strip() for line in text.splitlines()]
    cleaned_lines: list[str] = []
    blank_count = 0
    for line in lines:
        if not line:
            blank_count += 1
            if blank_count <= 1:
                cleaned_lines.append("")
        else:
            blank_count = 0
            cleaned_lines.append(line)
    result = "\n".join(cleaned_lines).strip()
    if len(result) > MAX_BODY_CHARS:
        result = result[:MAX_BODY_CHARS] + "\n...[truncated]"
    return result


def _extract_parts(payload: dict[str, Any], plain_parts: list[str], html_parts: list[str]) -> None:
    """Recursively collect text/plain and text/html parts from a Gmail MIME payload."""
    mime_type = payload.get("mimeType", "")
    body = payload.get("body", {})
    data = body.get("data")

    if mime_type == "text/plain" and data:
        plain_parts.append(_decode_base64url(data))
    elif mime_type == "text/html" and data:
        html_parts.append(_decode_base64url(data))

    for part in payload.get("parts", []) or []:
        _extract_parts(part, plain_parts, html_parts)


def parse_gmail_message(raw_msg: dict[str, Any]) -> dict[str, Any]:
    """Parse a raw Gmail API message resource into a normalized dictionary."""
    payload = raw_msg.get("payload", {})
    headers_list = payload.get("headers", [])
    headers = {h["name"].lower(): h["value"] for h in headers_list if "name" in h and "value" in h}

    from_raw = headers.get("from", "Unknown Sender")
    display_name, sender_email = parseaddr(from_raw)
    sender_display = display_name.strip() or sender_email or from_raw

    subject = headers.get("subject", "").strip() or "(No Subject)"
    recipient = headers.get("to", "").strip()

    date_raw = headers.get("date", "")
    received_at = _parse_email_timestamp(date_raw, raw_msg.get("internalDate"))

    plain_parts: list[str] = []
    html_parts: list[str] = []
    _extract_parts(payload, plain_parts, html_parts)

    if plain_parts:
        body_text = clean_text("\n".join(plain_parts))
    elif html_parts:
        body_text = html_to_clean_text("\n".join(html_parts))
    else:
        body_text = clean_text(raw_msg.get("snippet", ""))

    labels = raw_msg.get("labelIds", []) or []
    is_unread = "UNREAD" in labels

    return {
        "gmail_message_id": raw_msg["id"],
        "thread_id": raw_msg.get("threadId", raw_msg["id"]),
        "sender": sender_display,
        "sender_email": sender_email.lower(),
        "recipient": recipient,
        "subject": subject,
        "body_text": body_text,
        "snippet": clean_text(raw_msg.get("snippet", "")),
        "received_at": received_at,
        "labels": labels,
        "is_unread": is_unread,
        "message_id_header": headers.get("message-id", ""),
    }


def _parse_email_timestamp(date_header: str, internal_date_ms: str | None) -> str:
    """Convert email Date header or Gmail internalDate into ISO-8601 UTC string."""
    if date_header:
        try:
            dt = parsedate_to_datetime(date_header)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        except Exception:
            pass

    if internal_date_ms:
        try:
            ts = int(internal_date_ms) / 1000.0
            dt = datetime.fromtimestamp(ts, tz=timezone.utc)
            return dt.strftime("%Y-%m-%d %H:%M:%S")
        except Exception:
            pass

    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
