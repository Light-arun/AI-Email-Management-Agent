"""Inbox page: search, multi-filter email list, and detailed inspection."""

import streamlit as st

from src.config import CATEGORIES, URGENCY_LEVELS
from src.database.repository import EmailRepository
from src.ui.components import render_badges, render_email_detail_panel


def render_inbox(repo: EmailRepository) -> None:
    """Render the searchable and filterable Inbox."""
    st.title("Inbox")

    with st.expander("Search & Filters", expanded=True):
        f1, f2, f3, f4 = st.columns([2, 1, 1, 1])
        search = f1.text_input("Search subject, sender, or body", placeholder="e.g. invoice, meeting...")
        category = f2.selectbox("Category", ["All"] + CATEGORIES)
        urgency = f3.selectbox("Urgency", ["All"] + URGENCY_LEVELS)
        unread_only = f4.checkbox("Unread only", value=False)

        d1, d2, d3 = st.columns([2, 1, 1])
        sender_filter = d1.text_input("Filter by sender", placeholder="name or email@domain.com")
        use_date_filter = d2.checkbox("Filter by date range", value=False)
        date_from_str, date_to_str = "", ""
        if use_date_filter:
            date_from = d2.date_input("From")
            date_to = d3.date_input("To")
            date_from_str = date_from.strftime("%Y-%m-%d")
            date_to_str = date_to.strftime("%Y-%m-%d")

    emails = repo.list_emails(
        search=search,
        category=category,
        urgency=urgency,
        sender=sender_filter,
        date_from=date_from_str,
        date_to=date_to_str,
        unread_only=unread_only,
        limit=200,
    )

    st.caption(f"Showing {len(emails)} email(s)")

    if not emails:
        st.info("No emails match your current filters.")
        return

    list_col, detail_col = st.columns([1.1, 1.4], gap="large")

    if "inbox_selected_id" not in st.session_state or all(
        e["id"] != st.session_state["inbox_selected_id"] for e in emails
    ):
        st.session_state["inbox_selected_id"] = emails[0]["id"]

    with list_col:
        for item in emails:
            is_selected = item["id"] == st.session_state["inbox_selected_id"]
            with st.container(border=True):
                st.markdown(f"**{item['subject']}**")
                st.caption(f"{item['sender']} • {item['received_at']}")
                render_badges(item)
                if item.get("ai_summary"):
                    st.write(item["ai_summary"][:140] + ("..." if len(item["ai_summary"]) > 140 else ""))
                btn_label = "Viewing" if is_selected else "Open Email"
                if st.button(
                    btn_label,
                    key=f"inbox_open_{item['id']}",
                    disabled=is_selected,
                    use_container_width=True,
                ):
                    st.session_state["inbox_selected_id"] = item["id"]
                    st.rerun()

    with detail_col:
        selected = repo.get_email_by_id(st.session_state["inbox_selected_id"])
        if selected:
            with st.container(border=True):
                render_email_detail_panel(selected, repo, key_prefix="inbox")
