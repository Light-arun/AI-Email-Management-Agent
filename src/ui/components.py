"""Reusable Streamlit UI components for emails, badges, and status indicators."""

import html
from typing import Any

import streamlit as st

from src.config import CATEGORIES
from src.database.repository import EmailRepository


def render_badges(email: dict[str, Any]) -> None:
    """Render HTML badges for unread status, urgency level, and category."""
    urgency = html.escape(email.get("urgency_level", "Low"))
    category = html.escape(email.get("category", "Other"))
    unread_html = '<span class="unread-dot" title="Unread"></span>' if email.get("is_unread") else ""
    manual_tag = " (Manual)" if email.get("is_manual_category") else ""

    st.markdown(
        f"""
        {unread_html}
        <span class="badge urgency-{urgency}">{urgency}</span>
        <span class="badge cat-badge">{category}{manual_tag}</span>
        """,
        unsafe_allow_html=True,
    )


def render_email_detail_panel(email: dict[str, Any], repo: EmailRepository, key_prefix: str = "detail") -> None:
    """Render full email content, AI analysis, manual category override, and quick actions."""
    st.markdown(f"### {email.get('subject', '(No Subject)')}")
    st.caption(
        f"From: {email.get('sender', 'Unknown')} <{email.get('sender_email', '')}>  |  "
        f"Date: {email.get('received_at', '')}  |  Thread: `{email.get('thread_id', '')}`"
    )
    render_badges(email)

    col_ai, col_cat = st.columns([3, 1])
    with col_ai:
        st.info(
            f"**AI Summary:** {email.get('ai_summary') or 'Pending analysis.'}\n\n"
            f"**Urgency Reason:** {email.get('urgency_reason') or 'Not analyzed yet.'}"
        )
    with col_cat:
        current_cat = email.get("category", "Other")
        cat_index = CATEGORIES.index(current_cat) if current_cat in CATEGORIES else CATEGORIES.index("Other")
        new_cat = st.selectbox(
            "Category",
            CATEGORIES,
            index=cat_index,
            key=f"{key_prefix}_cat_{email['id']}",
        )
        if new_cat != current_cat:
            repo.update_category_manual(email["id"], new_cat)
            st.success(f"Updated category to {new_cat}")
            st.rerun()

    with st.expander("View Full Email Content", expanded=True):
        body = email.get("body_text") or email.get("snippet") or "(Empty body)"
        st.text_area(
            "Email Body",
            value=body,
            height=220,
            disabled=True,
            label_visibility="collapsed",
            key=f"{key_prefix}_body_{email['id']}",
        )

    btn_col1, btn_col2, _ = st.columns([1, 1, 2])
    with btn_col1:
        if st.button("Draft AI Reply", key=f"{key_prefix}_reply_{email['id']}", use_container_width=True):
            st.session_state["selected_reply_email_id"] = email["id"]
            st.session_state["nav_page"] = "AI Reply Assistant"
            st.rerun()
    with btn_col2:
        if st.button("Summarize Thread", key=f"{key_prefix}_thread_{email['id']}", use_container_width=True):
            st.session_state["selected_thread_id"] = email["thread_id"]
            st.session_state["nav_page"] = "Thread Summarizer"
            st.rerun()
