"""SQLite connection management and schema initialization."""

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from src.config import get_config


SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS emails (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    gmail_message_id TEXT NOT NULL UNIQUE,
    thread_id TEXT NOT NULL,
    sender TEXT NOT NULL,
    sender_email TEXT NOT NULL,
    recipient TEXT DEFAULT '',
    subject TEXT NOT NULL DEFAULT '(No Subject)',
    body_text TEXT NOT NULL DEFAULT '',
    snippet TEXT DEFAULT '',
    received_at TEXT NOT NULL,
    labels_json TEXT NOT NULL DEFAULT '[]',
    is_unread INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_emails_thread_id ON emails(thread_id);
CREATE INDEX IF NOT EXISTS idx_emails_received_at ON emails(received_at DESC);
CREATE INDEX IF NOT EXISTS idx_emails_sender_email ON emails(sender_email);

CREATE TABLE IF NOT EXISTS email_analysis (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email_id INTEGER NOT NULL UNIQUE,
    category TEXT NOT NULL DEFAULT 'Other',
    is_manual_category INTEGER NOT NULL DEFAULT 0,
    urgency_level TEXT NOT NULL DEFAULT 'Low',
    urgency_reason TEXT NOT NULL DEFAULT '',
    ai_summary TEXT NOT NULL DEFAULT '',
    processing_status TEXT NOT NULL DEFAULT 'pending',
    error_message TEXT DEFAULT '',
    model_used TEXT DEFAULT '',
    analyzed_at TEXT,
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (email_id) REFERENCES emails(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_analysis_category ON email_analysis(category);
CREATE INDEX IF NOT EXISTS idx_analysis_urgency ON email_analysis(urgency_level);
CREATE INDEX IF NOT EXISTS idx_analysis_status ON email_analysis(processing_status);

CREATE TABLE IF NOT EXISTS reply_drafts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email_id INTEGER NOT NULL,
    tone TEXT NOT NULL DEFAULT 'Professional',
    draft_subject TEXT NOT NULL DEFAULT '',
    draft_body TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'draft',
    gmail_sent_id TEXT DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    sent_at TEXT,
    FOREIGN KEY (email_id) REFERENCES emails(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_drafts_email_id ON reply_drafts(email_id);
CREATE INDEX IF NOT EXISTS idx_drafts_status ON reply_drafts(status);

CREATE TABLE IF NOT EXISTS thread_summaries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    thread_id TEXT NOT NULL UNIQUE,
    message_count INTEGER NOT NULL DEFAULT 0,
    short_summary TEXT NOT NULL DEFAULT '',
    discussion_points_json TEXT NOT NULL DEFAULT '[]',
    decisions_json TEXT NOT NULL DEFAULT '[]',
    pending_tasks_json TEXT NOT NULL DEFAULT '[]',
    deadlines_json TEXT NOT NULL DEFAULT '[]',
    action_items_json TEXT NOT NULL DEFAULT '[]',
    people_involved_json TEXT NOT NULL DEFAULT '[]',
    model_used TEXT DEFAULT '',
    summarized_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS sync_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sync_started_at TEXT NOT NULL DEFAULT (datetime('now')),
    sync_completed_at TEXT,
    emails_fetched INTEGER NOT NULL DEFAULT 0,
    emails_new INTEGER NOT NULL DEFAULT 0,
    emails_analyzed INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'running',
    error_message TEXT DEFAULT ''
);
"""


def init_db(db_path: Path | None = None) -> Path:
    """Create database directory, initialize tables, and return the database path."""
    target_path = db_path or get_config().database_path
    target_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(target_path) as conn:
        conn.executescript(SCHEMA_SQL)
        conn.commit()
    return target_path


@contextmanager
def get_connection(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    """Yield a SQLite connection with row factory and foreign keys enabled."""
    target_path = db_path or get_config().database_path
    target_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(target_path, timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
