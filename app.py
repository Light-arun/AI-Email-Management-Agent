"""Main Streamlit entry point for the AI Email Management Agent."""

import sys
from pathlib import Path

import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.ai.llm import check_ollama_health
from src.config import get_config
from src.database.connection import init_db
from src.database.repository import EmailRepository
from src.gmail.auth import get_auth_status
from src.services.sync_service import sync_and_analyze_emails
from src.ui.pages.categories import render_categories
from src.ui.pages.dashboard import render_dashboard
from src.ui.pages.inbox import render_inbox
from src.ui.pages.reply_assistant import render_reply_assistant
from src.ui.pages.reports_export import render_reports_export
from src.ui.pages.settings import render_settings
from src.ui.pages.thread_summarizer import render_thread_summarizer
from src.ui.pages.urgent_emails import render_urgent_emails
from src.ui.styles import inject_styles

PAGES = [
    "Dashboard",
    "Inbox",
    "Urgent Emails",
    "Categories",
    "AI Reply Assistant",
    "Thread Summarizer",
    "Reports & Excel Export",
    "Settings",
]


def main() -> None:
    cfg = get_config()
    st.set_page_config(
        page_title=cfg.app_name,
        page_icon="📧",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    inject_styles()
    init_db()
    repo = EmailRepository()

    if "nav_page" not in st.session_state:
        st.session_state["nav_page"] = "Dashboard"

    with st.sidebar:
        st.title("AI Email Agent")
        st.caption("Local AI • Gmail OAuth • SQLite")

        selected_page = st.radio(
            "Navigation",
            PAGES,
            index=PAGES.index(st.session_state["nav_page"]),
            key="nav_radio",
        )
        st.session_state["nav_page"] = selected_page

        st.divider()
        is_authed, _ = get_auth_status()
        ollama_ok, _, models = check_ollama_health()

        st.markdown(
            f"**Gmail:** {'🟢 Connected' if is_authed else '🔴 Not Connected'}\n\n"
            f"**Local AI:** {'🟢 Ready' if (ollama_ok and models) else '🟡 Check Settings'}"
        )

        if st.button("Sync & Analyze Emails", type="primary", use_container_width=True):
            progress_placeholder = st.empty()
            report = sync_and_analyze_emails(
                repo,
                run_ai=True,
                progress_callback=lambda msg: progress_placeholder.caption(msg),
            )
            progress_placeholder.empty()
            if report.error_message:
                st.error(report.error_message)
            else:
                st.success(
                    f"Synced {report.emails_new} new, analyzed {report.emails_analyzed}."
                )
                st.rerun()

    page = st.session_state["nav_page"]
    if page == "Dashboard":
        render_dashboard(repo)
    elif page == "Inbox":
        render_inbox(repo)
    elif page == "Urgent Emails":
        render_urgent_emails(repo)
    elif page == "Categories":
        render_categories(repo)
    elif page == "AI Reply Assistant":
        render_reply_assistant(repo)
    elif page == "Thread Summarizer":
        render_thread_summarizer(repo)
    elif page == "Reports & Excel Export":
        render_reports_export(repo)
    elif page == "Settings":
        render_settings(repo)


if __name__ == "__main__":
    main()
