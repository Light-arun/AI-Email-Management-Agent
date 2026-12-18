"""Tests for AI structured JSON parsing, workflows, and caching."""

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from src.ai.llm import LocalLLMError, parse_structured_json
from src.ai.schemas import EmailAnalysisResult
from src.database.connection import init_db
from src.database.repository import EmailRepository
from src.services.sync_service import analyze_pending_emails, get_or_create_thread_summary


def test_parse_structured_json_handles_markdown_fences():
    raw = """Here is the result:
    ```json
    {
      "category": "Finance",
      "urgency_level": "High",
      "urgency_reason": "Payment due in 2 days.",
      "ai_summary": "Invoice reminder for December."
    }
    ```
    """
    parsed = parse_structured_json(raw, EmailAnalysisResult)
    assert parsed.category == "Finance"
    assert parsed.urgency_level == "High"


def test_parse_structured_json_raises_on_invalid_json():
    with pytest.raises(LocalLLMError):
        parse_structured_json("not valid json at all", EmailAnalysisResult)


def test_analyze_pending_emails_caches_results_and_skips_processed(tmp_path: Path):
    db_path = tmp_path / "ai_cache.db"
    init_db(db_path)
    repo = EmailRepository(db_path)

    repo.upsert_email(
        {
            "gmail_message_id": "m1",
            "thread_id": "t1",
            "sender": "Stripe",
            "sender_email": "billing@stripe.com",
            "subject": "Payment Receipt",
            "body_text": "Your payment was processed.",
            "snippet": "Your payment was processed.",
            "received_at": "2026-12-18 08:00:00",
            "labels": ["INBOX"],
            "is_unread": False,
        }
    )

    mock_result = EmailAnalysisResult(
        category="Finance",
        urgency_level="Low",
        urgency_reason="Routine payment confirmation.",
        ai_summary="Receipt for recent payment.",
    )

    with patch("src.services.sync_service.analyze_email", return_value=(mock_result, "llama3.2:3b")) as mock_fn:
        analyzed, failed = analyze_pending_emails(repo)
        assert analyzed == 1
        assert failed == 0
        assert mock_fn.call_count == 1

        # Second run should NOT invoke AI again because it is cached as 'processed'
        analyzed_2, failed_2 = analyze_pending_emails(repo)
        assert analyzed_2 == 0
        assert failed_2 == 0
        assert mock_fn.call_count == 1


def test_thread_summary_uses_cache_when_message_count_unchanged(tmp_path: Path):
    db_path = tmp_path / "thread_cache.db"
    init_db(db_path)
    repo = EmailRepository(db_path)

    repo.upsert_email(
        {
            "gmail_message_id": "tm1",
            "thread_id": "thread-xyz",
            "sender": "Alice",
            "sender_email": "alice@example.com",
            "subject": "Launch Plan",
            "body_text": "We should launch on Monday.",
            "snippet": "We should launch...",
            "received_at": "2026-12-18 08:00:00",
            "labels": ["INBOX"],
            "is_unread": True,
        }
    )

    fake_summary = MagicMock()
    fake_summary.model_dump.return_value = {
        "short_summary": "Discussed Monday launch.",
        "discussion_points": ["Launch date"],
        "decisions": ["Target Monday"],
        "pending_tasks": ["Finalize QA"],
        "deadlines": ["Monday"],
        "action_items": ["Alice to send checklist"],
        "people_involved": ["Alice <alice@example.com>"],
    }

    with patch("src.services.sync_service.summarize_thread", return_value=(fake_summary, "llama3.2:3b")) as mock_sum:
        first = get_or_create_thread_summary(repo, "thread-xyz")
        assert first["from_cache"] is False
        assert mock_sum.call_count == 1

        second = get_or_create_thread_summary(repo, "thread-xyz")
        assert second["from_cache"] is True
        assert mock_sum.call_count == 1
