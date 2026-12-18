"""Settings page: Gmail OAuth 2.0, local Ollama LLM status, and sync history."""

import streamlit as st

from src.ai.llm import check_ollama_health
from src.config import get_config
from src.database.repository import EmailRepository
from src.gmail.auth import (
    GmailAuthError,
    disconnect_gmail,
    get_auth_status,
    get_gmail_credentials,
)
from src.services.sync_service import analyze_pending_emails, sync_and_analyze_emails


def render_settings(repo: EmailRepository) -> None:
    """Render Gmail OAuth, local LLM configuration, and sync logs."""
    st.title("Settings")
    cfg = get_config()

    # 1. Gmail OAuth 2.0 Section
    st.subheader("1. Gmail OAuth 2.0 Connection")
    is_authed, auth_msg = get_auth_status()
    if is_authed:
        st.success(auth_msg)
    else:
        st.warning(auth_msg)

    g1, g2 = st.columns([1, 1])
    with g1:
        if st.button("Connect / Authorize Gmail Account", type="primary"):
            try:
                with st.spinner("Opening Google OAuth browser consent flow..."):
                    get_gmail_credentials(interactive=True)
                st.success("Gmail account authorized successfully!")
                st.rerun()
            except GmailAuthError as exc:
                st.error(str(exc))

    with g2:
        if is_authed and st.button("Disconnect Gmail Account"):
            disconnect_gmail()
            st.info("Local Gmail OAuth token removed.")
            st.rerun()

    st.caption(
        f"Expected OAuth client file: `{cfg.gmail_credentials_path}`  |  "
        "Tokens are stored locally and never displayed in the UI."
    )

    st.divider()

    # 2. Local AI Model (Ollama)
    st.subheader("2. Local AI Model (Ollama)")
    ollama_ok, ollama_msg, models = check_ollama_health()
    if ollama_ok and models:
        st.success(ollama_msg)
    elif ollama_ok:
        st.warning(ollama_msg)
    else:
        st.error(ollama_msg)

    st.markdown(
        f"- **Base URL:** `{cfg.ollama_base_url}`\n"
        f"- **Configured Model:** `{cfg.ollama_model}`\n"
        f"- **Temperature:** `{cfg.ollama_temperature}`\n"
        f"- **Timeout:** `{cfg.ollama_timeout}s`"
    )
    if models:
        st.caption(f"Detected local models: {', '.join(models)}")

    st.divider()

    # 3. Synchronization & Pending Analysis
    st.subheader("3. Synchronization & AI Processing")
    s1, s2 = st.columns(2)
    max_fetch = s1.number_input(
        "Emails per Sync",
        min_value=5,
        max_value=100,
        value=cfg.gmail_max_sync_results,
        step=5,
    )

    if s1.button("Sync Gmail & Analyze Now"):
        status_box = st.empty()
        report = sync_and_analyze_emails(
            repo,
            max_results=int(max_fetch),
            run_ai=True,
            progress_callback=lambda msg: status_box.info(msg),
        )
        status_box.empty()
        if report.error_message:
            st.error(report.error_message)
        else:
            st.success(
                f"Sync complete: {report.emails_fetched} fetched, "
                f"{report.emails_new} new, {report.emails_analyzed} analyzed, "
                f"{report.emails_failed} failed."
            )

    if s2.button("Re-run AI on Pending / Failed Emails"):
        status_box = st.empty()
        analyzed, failed = analyze_pending_emails(
            repo,
            limit=50,
            progress_callback=lambda msg: status_box.info(msg),
        )
        status_box.empty()
        st.info(f"Processed pending queue: {analyzed} analyzed, {failed} failed.")

    st.divider()

    # 4. Sync History
    st.subheader("4. Recent Synchronization History")
    logs = repo.get_recent_sync_logs(limit=10)
    if not logs:
        st.caption("No synchronization runs recorded yet.")
    else:
        st.dataframe(logs, use_container_width=True, hide_index=True)
