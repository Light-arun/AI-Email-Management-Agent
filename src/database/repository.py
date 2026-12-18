"""Repository layer for all SQLite CRUD and query operations."""

import json
from pathlib import Path
from typing import Any

from src.database.connection import get_connection


class EmailRepository:
    """Data access layer for emails, AI analysis, drafts, thread summaries, and sync logs."""

    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = db_path

    # ------------------------------------------------------------------
    # Emails & Analysis
    # ------------------------------------------------------------------

    def email_exists(self, gmail_message_id: str) -> bool:
        """Check whether a Gmail message ID is already stored."""
        with get_connection(self.db_path) as conn:
            row = conn.execute(
                "SELECT 1 FROM emails WHERE gmail_message_id = ?",
                (gmail_message_id,),
            ).fetchone()
            return row is not None

    def upsert_email(self, email_data: dict[str, Any]) -> tuple[int, bool]:
        """Insert a new email or update its read/labels metadata if it already exists.

        Returns (email_id, is_new).
        """
        labels_json = json.dumps(email_data.get("labels", []))
        with get_connection(self.db_path) as conn:
            existing = conn.execute(
                "SELECT id FROM emails WHERE gmail_message_id = ?",
                (email_data["gmail_message_id"],),
            ).fetchone()

            if existing:
                email_id = int(existing["id"])
                conn.execute(
                    """
                    UPDATE emails
                    SET labels_json = ?, is_unread = ?
                    WHERE id = ?
                    """,
                    (labels_json, int(bool(email_data.get("is_unread", True))), email_id),
                )
                return email_id, False

            cursor = conn.execute(
                """
                INSERT INTO emails (
                    gmail_message_id, thread_id, sender, sender_email, recipient,
                    subject, body_text, snippet, received_at, labels_json, is_unread
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    email_data["gmail_message_id"],
                    email_data["thread_id"],
                    email_data["sender"],
                    email_data["sender_email"],
                    email_data.get("recipient", ""),
                    email_data.get("subject", "(No Subject)"),
                    email_data.get("body_text", ""),
                    email_data.get("snippet", ""),
                    email_data["received_at"],
                    labels_json,
                    int(bool(email_data.get("is_unread", True))),
                ),
            )
            email_id = int(cursor.lastrowid)
            conn.execute(
                """
                INSERT INTO email_analysis (email_id, processing_status)
                VALUES (?, 'pending')
                """,
                (email_id,),
            )
            return email_id, True

    def get_pending_emails(self, limit: int = 50) -> list[dict[str, Any]]:
        """Return emails whose AI analysis is pending or previously failed."""
        with get_connection(self.db_path) as conn:
            rows = conn.execute(
                """
                SELECT e.*, a.processing_status, a.is_manual_category
                FROM emails e
                JOIN email_analysis a ON e.id = a.email_id
                WHERE a.processing_status IN ('pending', 'failed')
                ORDER BY e.received_at DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
            return [dict(r) for r in rows]

    def save_analysis(
        self,
        email_id: int,
        *,
        category: str,
        urgency_level: str,
        urgency_reason: str,
        ai_summary: str,
        model_used: str,
        processing_status: str = "processed",
        error_message: str = "",
    ) -> None:
        """Persist AI analysis results while preserving manual category overrides."""
        with get_connection(self.db_path) as conn:
            existing = conn.execute(
                "SELECT category, is_manual_category FROM email_analysis WHERE email_id = ?",
                (email_id,),
            ).fetchone()

            if existing and existing["is_manual_category"]:
                final_category = existing["category"]
            else:
                final_category = category

            conn.execute(
                """
                UPDATE email_analysis
                SET category = ?,
                    urgency_level = ?,
                    urgency_reason = ?,
                    ai_summary = ?,
                    processing_status = ?,
                    error_message = ?,
                    model_used = ?,
                    analyzed_at = datetime('now'),
                    updated_at = datetime('now')
                WHERE email_id = ?
                """,
                (
                    final_category,
                    urgency_level,
                    urgency_reason,
                    ai_summary,
                    processing_status,
                    error_message,
                    model_used,
                    email_id,
                ),
            )

    def mark_analysis_failed(self, email_id: int, error_message: str) -> None:
        """Record an analysis failure without overwriting prior valid fields."""
        with get_connection(self.db_path) as conn:
            conn.execute(
                """
                UPDATE email_analysis
                SET processing_status = 'failed',
                    error_message = ?,
                    updated_at = datetime('now')
                WHERE email_id = ?
                """,
                (error_message[:500], email_id),
            )

    def update_category_manual(self, email_id: int, category: str) -> None:
        """Allow the user to manually override an email's category."""
        with get_connection(self.db_path) as conn:
            conn.execute(
                """
                UPDATE email_analysis
                SET category = ?,
                    is_manual_category = 1,
                    updated_at = datetime('now')
                WHERE email_id = ?
                """,
                (category, email_id),
            )

    def get_email_by_id(self, email_id: int) -> dict[str, Any] | None:
        """Fetch a single email joined with its analysis and latest reply status."""
        with get_connection(self.db_path) as conn:
            row = conn.execute(
                """
                SELECT
                    e.*,
                    COALESCE(a.category, 'Other') AS category,
                    COALESCE(a.is_manual_category, 0) AS is_manual_category,
                    COALESCE(a.urgency_level, 'Low') AS urgency_level,
                    COALESCE(a.urgency_reason, '') AS urgency_reason,
                    COALESCE(a.ai_summary, '') AS ai_summary,
                    COALESCE(a.processing_status, 'pending') AS processing_status,
                    COALESCE(a.error_message, '') AS error_message,
                    COALESCE(a.model_used, '') AS model_used,
                    a.analyzed_at,
                    (
                        SELECT d.status FROM reply_drafts d
                        WHERE d.email_id = e.id
                        ORDER BY d.updated_at DESC, d.id DESC
                        LIMIT 1
                    ) AS reply_status
                FROM emails e
                LEFT JOIN email_analysis a ON e.id = a.email_id
                WHERE e.id = ?
                """,
                (email_id,),
            ).fetchone()
            return dict(row) if row else None

    def list_emails(
        self,
        *,
        search: str = "",
        category: str = "All",
        urgency: str = "All",
        sender: str = "",
        date_from: str = "",
        date_to: str = "",
        unread_only: bool = False,
        limit: int = 200,
    ) -> list[dict[str, Any]]:
        """Query emails with optional search and attribute filters."""
        clauses: list[str] = []
        params: list[Any] = []

        if search.strip():
            term = f"%{search.strip()}%"
            clauses.append(
                "(e.subject LIKE ? OR e.sender LIKE ? OR e.sender_email LIKE ? OR e.body_text LIKE ?)"
            )
            params.extend([term, term, term, term])

        if category and category != "All":
            clauses.append("a.category = ?")
            params.append(category)

        if urgency and urgency != "All":
            clauses.append("a.urgency_level = ?")
            params.append(urgency)

        if sender.strip():
            s_term = f"%{sender.strip()}%"
            clauses.append("(e.sender LIKE ? OR e.sender_email LIKE ?)")
            params.extend([s_term, s_term])

        if date_from:
            clauses.append("substr(e.received_at, 1, 10) >= ?")
            params.append(date_from)

        if date_to:
            clauses.append("substr(e.received_at, 1, 10) <= ?")
            params.append(date_to)

        if unread_only:
            clauses.append("e.is_unread = 1")

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""

        query = f"""
            SELECT
                e.*,
                COALESCE(a.category, 'Other') AS category,
                COALESCE(a.is_manual_category, 0) AS is_manual_category,
                COALESCE(a.urgency_level, 'Low') AS urgency_level,
                COALESCE(a.urgency_reason, '') AS urgency_reason,
                COALESCE(a.ai_summary, '') AS ai_summary,
                COALESCE(a.processing_status, 'pending') AS processing_status,
                COALESCE(a.error_message, '') AS error_message,
                COALESCE(
                    (
                        SELECT d.status FROM reply_drafts d
                        WHERE d.email_id = e.id
                        ORDER BY d.updated_at DESC, d.id DESC
                        LIMIT 1
                    ),
                    'No Reply'
                ) AS reply_status
            FROM emails e
            LEFT JOIN email_analysis a ON e.id = a.email_id
            {where_sql}
            ORDER BY e.received_at DESC
            LIMIT ?
        """
        params.append(limit)

        with get_connection(self.db_path) as conn:
            rows = conn.execute(query, tuple(params)).fetchall()
            return [dict(r) for r in rows]

    def get_dashboard_metrics(self) -> dict[str, int]:
        """Compute summary metrics for the dashboard."""
        with get_connection(self.db_path) as conn:
            row = conn.execute(
                """
                SELECT
                    COUNT(e.id) AS total_emails,
                    COALESCE(SUM(CASE WHEN e.is_unread = 1 THEN 1 ELSE 0 END), 0) AS unread_emails,
                    COALESCE(SUM(CASE WHEN a.category = 'Important' THEN 1 ELSE 0 END), 0) AS important_emails,
                    COALESCE(SUM(CASE WHEN a.urgency_level IN ('Critical', 'High') THEN 1 ELSE 0 END), 0) AS urgent_emails,
                    COALESCE(SUM(CASE WHEN a.processing_status = 'processed' THEN 1 ELSE 0 END), 0) AS categorized_emails,
                    (
                        SELECT COUNT(*) FROM reply_drafts WHERE status = 'draft'
                    ) AS pending_replies
                FROM emails e
                LEFT JOIN email_analysis a ON e.id = a.email_id
                """
            ).fetchone()
            return dict(row) if row else {
                "total_emails": 0,
                "unread_emails": 0,
                "important_emails": 0,
                "urgent_emails": 0,
                "categorized_emails": 0,
                "pending_replies": 0,
            }

    # ------------------------------------------------------------------
    # Reply Drafts
    # ------------------------------------------------------------------

    def save_reply_draft(
        self,
        email_id: int,
        tone: str,
        draft_subject: str,
        draft_body: str,
    ) -> int:
        """Create or update the active draft for an email."""
        with get_connection(self.db_path) as conn:
            existing = conn.execute(
                """
                SELECT id FROM reply_drafts
                WHERE email_id = ? AND status = 'draft'
                ORDER BY id DESC LIMIT 1
                """,
                (email_id,),
            ).fetchone()

            if existing:
                draft_id = int(existing["id"])
                conn.execute(
                    """
                    UPDATE reply_drafts
                    SET tone = ?, draft_subject = ?, draft_body = ?, updated_at = datetime('now')
                    WHERE id = ?
                    """,
                    (tone, draft_subject, draft_body, draft_id),
                )
                return draft_id

            cursor = conn.execute(
                """
                INSERT INTO reply_drafts (email_id, tone, draft_subject, draft_body, status)
                VALUES (?, ?, ?, ?, 'draft')
                """,
                (email_id, tone, draft_subject, draft_body),
            )
            return int(cursor.lastrowid)

    def get_latest_draft(self, email_id: int) -> dict[str, Any] | None:
        """Return the most recent reply draft for an email."""
        with get_connection(self.db_path) as conn:
            row = conn.execute(
                """
                SELECT * FROM reply_drafts
                WHERE email_id = ?
                ORDER BY updated_at DESC, id DESC
                LIMIT 1
                """,
                (email_id,),
            ).fetchone()
            return dict(row) if row else None

    def mark_draft_sent(self, draft_id: int, gmail_sent_id: str) -> None:
        """Mark a draft as sent after explicit user confirmation and Gmail API success."""
        with get_connection(self.db_path) as conn:
            conn.execute(
                """
                UPDATE reply_drafts
                SET status = 'sent',
                    gmail_sent_id = ?,
                    sent_at = datetime('now'),
                    updated_at = datetime('now')
                WHERE id = ?
                """,
                (gmail_sent_id, draft_id),
            )

    # ------------------------------------------------------------------
    # Threads & Thread Summaries
    # ------------------------------------------------------------------

    def list_threads(self, min_messages: int = 1) -> list[dict[str, Any]]:
        """List email threads ordered by latest message timestamp."""
        with get_connection(self.db_path) as conn:
            rows = conn.execute(
                """
                SELECT
                    e.thread_id,
                    COUNT(e.id) AS message_count,
                    MAX(e.received_at) AS latest_received_at,
                    (
                        SELECT subject FROM emails e2
                        WHERE e2.thread_id = e.thread_id
                        ORDER BY e2.received_at ASC LIMIT 1
                    ) AS subject,
                    CASE WHEN ts.id IS NOT NULL AND ts.message_count = COUNT(e.id)
                         THEN 1 ELSE 0 END AS has_cached_summary
                FROM emails e
                LEFT JOIN thread_summaries ts ON ts.thread_id = e.thread_id
                GROUP BY e.thread_id
                HAVING COUNT(e.id) >= ?
                ORDER BY latest_received_at DESC
                """,
                (min_messages,),
            ).fetchall()
            return [dict(r) for r in rows]

    def get_thread_messages(self, thread_id: str) -> list[dict[str, Any]]:
        """Return all stored messages in a thread ordered chronologically."""
        with get_connection(self.db_path) as conn:
            rows = conn.execute(
                """
                SELECT * FROM emails
                WHERE thread_id = ?
                ORDER BY received_at ASC, id ASC
                """,
                (thread_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    def get_thread_summary(self, thread_id: str) -> dict[str, Any] | None:
        """Retrieve cached thread summary if available."""
        with get_connection(self.db_path) as conn:
            row = conn.execute(
                "SELECT * FROM thread_summaries WHERE thread_id = ?",
                (thread_id,),
            ).fetchone()
            if not row:
                return None
            data = dict(row)
            for key in (
                "discussion_points",
                "decisions",
                "pending_tasks",
                "deadlines",
                "action_items",
                "people_involved",
            ):
                data[key] = json.loads(data.pop(f"{key}_json", "[]"))
            return data

    def save_thread_summary(
        self,
        thread_id: str,
        message_count: int,
        summary_data: dict[str, Any],
        model_used: str,
    ) -> None:
        """Insert or update a cached thread summary."""
        with get_connection(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO thread_summaries (
                    thread_id, message_count, short_summary,
                    discussion_points_json, decisions_json, pending_tasks_json,
                    deadlines_json, action_items_json, people_involved_json,
                    model_used, summarized_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))
                ON CONFLICT(thread_id) DO UPDATE SET
                    message_count = excluded.message_count,
                    short_summary = excluded.short_summary,
                    discussion_points_json = excluded.discussion_points_json,
                    decisions_json = excluded.decisions_json,
                    pending_tasks_json = excluded.pending_tasks_json,
                    deadlines_json = excluded.deadlines_json,
                    action_items_json = excluded.action_items_json,
                    people_involved_json = excluded.people_involved_json,
                    model_used = excluded.model_used,
                    summarized_at = datetime('now')
                """,
                (
                    thread_id,
                    message_count,
                    summary_data.get("short_summary", ""),
                    json.dumps(summary_data.get("discussion_points", [])),
                    json.dumps(summary_data.get("decisions", [])),
                    json.dumps(summary_data.get("pending_tasks", [])),
                    json.dumps(summary_data.get("deadlines", [])),
                    json.dumps(summary_data.get("action_items", [])),
                    json.dumps(summary_data.get("people_involved", [])),
                    model_used,
                ),
            )

    # ------------------------------------------------------------------
    # Sync History
    # ------------------------------------------------------------------

    def start_sync_log(self) -> int:
        """Create a sync history record and return its ID."""
        with get_connection(self.db_path) as conn:
            cursor = conn.execute(
                "INSERT INTO sync_history (status) VALUES ('running')"
            )
            return int(cursor.lastrowid)

    def complete_sync_log(
        self,
        sync_id: int,
        *,
        emails_fetched: int,
        emails_new: int,
        emails_analyzed: int,
        status: str = "completed",
        error_message: str = "",
    ) -> None:
        """Finalize a sync history record."""
        with get_connection(self.db_path) as conn:
            conn.execute(
                """
                UPDATE sync_history
                SET sync_completed_at = datetime('now'),
                    emails_fetched = ?,
                    emails_new = ?,
                    emails_analyzed = ?,
                    status = ?,
                    error_message = ?
                WHERE id = ?
                """,
                (emails_fetched, emails_new, emails_analyzed, status, error_message, sync_id),
            )

    def get_recent_sync_logs(self, limit: int = 10) -> list[dict[str, Any]]:
        """Return recent synchronization history entries."""
        with get_connection(self.db_path) as conn:
            rows = conn.execute(
                "SELECT * FROM sync_history ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [dict(r) for r in rows]
