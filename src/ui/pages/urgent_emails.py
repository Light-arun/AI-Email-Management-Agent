"""Urgent Emails page: prioritized Critical and High urgency messages."""

import streamlit as st

from src.database.repository import EmailRepository
from src.ui.components import render_badges, render_email_detail_panel


def render_urgent_emails(repo: EmailRepository) -> None:
    """Render Critical and High urgency emails with explanations and quick actions."""
    st.title("Urgent Emails")
    st.caption("Messages requiring immediate attention based on deadlines, requests, and risk.")

    urgency_choice = st.radio(
        "Filter Urgency",
        ["Critical & High", "Critical Only", "High Only"],
        horizontal=True,
    )

    all_emails = repo.list_emails(limit=300)
    if urgency_choice == "Critical Only":
        urgent = [e for e in all_emails if e.get("urgency_level") == "Critical"]
    elif urgency_choice == "High Only":
        urgent = [e for e in all_emails if e.get("urgency_level") == "High"]
    else:
        urgent = [
            e for e in all_emails if e.get("urgency_level") in ("Critical", "High")
        ]

    # Sort Critical before High
    priority_rank = {"Critical": 0, "High": 1}
    urgent.sort(key=lambda x: priority_rank.get(x.get("urgency_level", "High"), 2))

    if not urgent:
        st.success("No urgent emails found for the selected filter.")
        return

    for item in urgent:
        with st.container(border=True):
            st.markdown(f"**{item['subject']}**")
            st.caption(f"{item['sender']} <{item['sender_email']}> • {item['received_at']}")
            render_badges(item)
            st.warning(f"**Why Urgent:** {item.get('urgency_reason') or 'Flagged by AI.'}")
            if item.get("ai_summary"):
                st.write(f"**Summary:** {item['ai_summary']}")
            with st.expander("Open Full Email & Actions"):
                render_email_detail_panel(item, repo, key_prefix="urgent")
