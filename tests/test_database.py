"""Tests for SQLite schema initialization and EmailRepository operations."""

from pathlib import Path

from src.database.connection import init_db
from src.database.repository import EmailRepository


def _sample_email(msg_id: str = "msg-1", thread_id: str = "thr-1") -> dict:
    return {
        "gmail_message_id": msg_id,
        "thread_id": thread_id,
        "sender": "Alice Smith",
        "sender_email": "alice@example.com",
        "recipient": "me@example.com",
        "subject": "Project Deadline Tomorrow",
        "body_text": "Please review the Q4 report before 5 PM tomorrow.",
        "snippet": "Please review the Q4 report...",
        "received_at": "2026-12-18 08:00:00",
        "labels": ["INBOX", "UNREAD"],
        "is_unread": True,
    }


def test_upsert_prevents_duplicates_and_preserves_manual_category(tmp_path: Path):
    db_path = tmp_path / "test.db"
    init_db(db_path)
    repo = EmailRepository(db_path)

    email_id, is_new = repo.upsert_email(_sample_email("msg-100"))
    assert is_new is True
    assert repo.email_exists("msg-100") is True

    # Re-upserting same Gmail message ID should not create a duplicate
    same_id, is_new_again = repo.upsert_email(_sample_email("msg-100"))
    assert is_new_again is False
    assert same_id == email_id

    # Manual category override must be preserved even if AI analysis runs
    repo.update_category_manual(email_id, "Finance")
    repo.save_analysis(
        email_id,
        category="Work",
        urgency_level="High",
        urgency_reason="Deadline mentioned for tomorrow.",
        ai_summary="Alice requested a Q4 report review.",
        model_used="llama3.2:3b",
    )

    stored = repo.get_email_by_id(email_id)
    assert stored is not None
    assert stored["category"] == "Finance"
    assert stored["is_manual_category"] == 1
    assert stored["urgency_level"] == "High"


def test_dashboard_metrics_and_draft_lifecycle(tmp_path: Path):
    db_path = tmp_path / "test.db"
    init_db(db_path)
    repo = EmailRepository(db_path)

    eid, _ = repo.upsert_email(_sample_email("msg-200"))
    repo.save_analysis(
        eid,
        category="Important",
        urgency_level="Critical",
        urgency_reason="Immediate action required.",
        ai_summary="Urgent review.",
        model_used="llama3.2:3b",
    )

    draft_id = repo.save_reply_draft(eid, "Professional", "Re: Project", "Will review shortly.")
    metrics = repo.get_dashboard_metrics()
    assert metrics["total_emails"] == 1
    assert metrics["unread_emails"] == 1
    assert metrics["important_emails"] == 1
    assert metrics["urgent_emails"] == 1
    assert metrics["pending_replies"] == 1

    repo.mark_draft_sent(draft_id, "gmail-sent-999")
    metrics_after = repo.get_dashboard_metrics()
    assert metrics_after["pending_replies"] == 0
