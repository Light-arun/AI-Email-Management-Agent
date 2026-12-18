"""Categories page: browse emails by AI category and manually recategorize."""

import streamlit as st

from src.config import CATEGORIES
from src.database.repository import EmailRepository
from src.ui.components import render_badges, render_email_detail_panel


def render_categories(repo: EmailRepository) -> None:
    """Render category tabs with counts and manual category management."""
    st.title("Categories")
    st.caption("Browse AI-categorized emails or manually adjust any email's category.")

    all_emails = repo.list_emails(limit=500)
    counts = {cat: 0 for cat in CATEGORIES}
    for e in all_emails:
        cat = e.get("category", "Other")
        counts[cat] = counts.get(cat, 0) + 1

    selected_cat = st.selectbox(
        "Select Category",
        CATEGORIES,
        format_func=lambda c: f"{c} ({counts.get(c, 0)})",
    )

    filtered = [e for e in all_emails if e.get("category") == selected_cat]
    st.caption(f"{len(filtered)} email(s) in **{selected_cat}**")

    if not filtered:
        st.info(f"No emails in {selected_cat}.")
        return

    for item in filtered:
        with st.container(border=True):
            st.markdown(f"**{item['subject']}**")
            st.caption(f"{item['sender']} • {item['received_at']}")
            render_badges(item)
            if item.get("ai_summary"):
                st.write(item["ai_summary"])
            with st.expander("Inspect & Change Category"):
                render_email_detail_panel(item, repo, key_prefix="catpage")
