"""Tests for Gmail MIME parsing and HTML sanitization."""

import base64

from src.gmail.parser import html_to_clean_text, parse_gmail_message


def _b64(text: str) -> str:
    return base64.urlsafe_b64encode(text.encode("utf-8")).decode("utf-8")


def test_html_to_clean_text_strips_scripts_and_styles():
    raw_html = """
    <html>
      <head><style>body { color: red; }</style></head>
      <body>
        <script>alert('xss');</script>
        <p>Hello Team,</p>
        <p>Invoice #123 is due Friday.</p>
      </body>
    </html>
    """
    cleaned = html_to_clean_text(raw_html)
    assert "alert('xss')" not in cleaned
    assert "color: red" not in cleaned
    assert "Hello Team," in cleaned
    assert "Invoice #123 is due Friday." in cleaned


def test_parse_gmail_message_extracts_metadata_and_plain_body():
    raw_msg = {
        "id": "abc123",
        "threadId": "thr456",
        "labelIds": ["INBOX", "UNREAD"],
        "snippet": "Meeting at 3 PM",
        "payload": {
            "headers": [
                {"name": "From", "value": "Bob Jones <bob@company.com>"},
                {"name": "To", "value": "user@company.com"},
                {"name": "Subject", "value": "Quarterly Sync"},
                {"name": "Date", "value": "Fri, 18 Dec 2026 09:30:00 +0000"},
            ],
            "mimeType": "multipart/alternative",
            "parts": [
                {
                    "mimeType": "text/plain",
                    "body": {"data": _b64("Hi,\n\nLet's meet at 3 PM.\n\nThanks,\nBob")},
                },
                {
                    "mimeType": "text/html",
                    "body": {"data": _b64("<p>Hi, Let's meet at 3 PM.</p>")},
                },
            ],
        },
    }

    parsed = parse_gmail_message(raw_msg)
    assert parsed["gmail_message_id"] == "abc123"
    assert parsed["thread_id"] == "thr456"
    assert parsed["sender"] == "Bob Jones"
    assert parsed["sender_email"] == "bob@company.com"
    assert parsed["subject"] == "Quarterly Sync"
    assert parsed["is_unread"] is True
    assert "Let's meet at 3 PM." in parsed["body_text"]
    assert parsed["received_at"] == "2026-12-18 09:30:00"
