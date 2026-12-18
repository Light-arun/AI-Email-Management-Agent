"""Service layer orchestrating Gmail sync, AI analysis, and thread summarization."""

from dataclasses import dataclass
from typing import Callable

from src.ai.analyzer import analyze_email
from src.ai.llm import LocalLLMError
from src.ai.thread_summarizer import summarize_thread
from src.config import get_config
from src.database.repository import EmailRepository
from src.gmail.auth import GmailAuthError
from src.gmail.client import GmailClient, GmailClientError


@dataclass
class SyncReport:
    """Summary of a Gmail synchronization and AI analysis run."""

    emails_fetched: int
    emails_new: int
    emails_analyzed: int
    emails_failed: int
    error_message: str = ""


def sync_and_analyze_emails(
    repo: EmailRepository,
    *,
    max_results: int | None = None,
    run_ai: bool = True,
    progress_callback: Callable[[str], None] | None = None,
) -> SyncReport:
    """Fetch new emails from Gmail, store in SQLite, and analyze unprocessed emails."""
    cfg = get_config()
    fetch_limit = max_results or cfg.gmail_max_sync_results
    sync_id = repo.start_sync_log()

    emails_fetched = 0
    emails_new = 0
    emails_analyzed = 0
    emails_failed = 0

    try:
        if progress_callback:
            progress_callback("Connecting to Gmail API...")
        client = GmailClient(interactive_auth=False)

        if progress_callback:
            progress_callback(f"Fetching up to {fetch_limit} recent inbox messages...")
        raw_messages = client.fetch_recent_messages(max_results=fetch_limit)
        emails_fetched = len(raw_messages)

        for msg in raw_messages:
            _, is_new = repo.upsert_email(msg)
            if is_new:
                emails_new += 1

        if run_ai:
            analyzed, failed = analyze_pending_emails(
                repo, limit=fetch_limit, progress_callback=progress_callback
            )
            emails_analyzed = analyzed
            emails_failed = failed

        repo.complete_sync_log(
            sync_id,
            emails_fetched=emails_fetched,
            emails_new=emails_new,
            emails_analyzed=emails_analyzed,
            status="completed",
        )
        return SyncReport(
            emails_fetched=emails_fetched,
            emails_new=emails_new,
            emails_analyzed=emails_analyzed,
            emails_failed=emails_failed,
        )

    except (GmailAuthError, GmailClientError) as exc:
        repo.complete_sync_log(
            sync_id,
            emails_fetched=emails_fetched,
            emails_new=emails_new,
            emails_analyzed=emails_analyzed,
            status="failed",
            error_message=str(exc),
        )
        return SyncReport(
            emails_fetched=emails_fetched,
            emails_new=emails_new,
            emails_analyzed=emails_analyzed,
            emails_failed=emails_failed,
            error_message=str(exc),
        )
    except Exception as exc:
        repo.complete_sync_log(
            sync_id,
            emails_fetched=emails_fetched,
            emails_new=emails_new,
            emails_analyzed=emails_analyzed,
            status="failed",
            error_message=str(exc),
        )
        return SyncReport(
            emails_fetched=emails_fetched,
            emails_new=emails_new,
            emails_analyzed=emails_analyzed,
            emails_failed=emails_failed,
            error_message=f"Unexpected sync error: {exc}",
        )


def analyze_pending_emails(
    repo: EmailRepository,
    *,
    limit: int = 50,
    progress_callback: Callable[[str], None] | None = None,
) -> tuple[int, int]:
    """Analyze only emails that have not been successfully processed yet."""
    pending = repo.get_pending_emails(limit=limit)
    analyzed = 0
    failed = 0

    for idx, email in enumerate(pending, start=1):
        if progress_callback:
            progress_callback(
                f"Analyzing email {idx}/{len(pending)}: {email.get('subject', '')[:45]}..."
            )
        try:
            result, model_used = analyze_email(email)
            repo.save_analysis(
                email_id=email["id"],
                category=result.category,
                urgency_level=result.urgency_level,
                urgency_reason=result.urgency_reason,
                ai_summary=result.ai_summary,
                model_used=model_used,
            )
            analyzed += 1
        except LocalLLMError as exc:
            repo.mark_analysis_failed(email["id"], str(exc))
            failed += 1

    return analyzed, failed


def get_or_create_thread_summary(
    repo: EmailRepository,
    thread_id: str,
    *,
    force_refresh: bool = False,
) -> dict:
    """Return cached thread summary unless new messages arrived or force_refresh is True."""
    messages = repo.get_thread_messages(thread_id)
    if not messages:
        raise ValueError(f"No messages found for thread {thread_id}")

    cached = repo.get_thread_summary(thread_id)
    if cached and not force_refresh and cached.get("message_count") == len(messages):
        cached["from_cache"] = True
        return cached

    result, model_used = summarize_thread(messages)
    summary_dict = result.model_dump()
    repo.save_thread_summary(
        thread_id=thread_id,
        message_count=len(messages),
        summary_data=summary_dict,
        model_used=model_used,
    )
    saved = repo.get_thread_summary(thread_id) or summary_dict
    saved["from_cache"] = False
    return saved
