"""Dashboard page: key metrics, urgent alerts, recent emails, and Pandas/Streamlit charts."""

import pandas as pd
import streamlit as st

from src.database.repository import EmailRepository
from src.ui.components import render_badges


def render_dashboard(repo: EmailRepository) -> None:
    """Render the main overview dashboard."""
    st.title("Dashboard")
    st.caption("Real-time overview of your synchronized Gmail inbox and local AI insights.")

    metrics = repo.get_dashboard_metrics()
    c1, c2, c3, c4, c5, c6 = st.columns(6)
    c1.metric("Total Emails", metrics["total_emails"])
    c2.metric("Unread", metrics["unread_emails"])
    c3.metric("Important", metrics["important_emails"])
    c4.metric("Urgent", metrics["urgent_emails"])
    c5.metric("Categorized", metrics["categorized_emails"])
    c6.metric("Pending Replies", metrics["pending_replies"])

    emails = repo.list_emails(limit=500)
    if not emails:
        st.info(
            "No emails stored yet. Connect Gmail in **Settings** and click **Sync & Analyze** in the sidebar."
        )
        return

    df = pd.DataFrame(emails)

    st.divider()
    chart_col1, chart_col2 = st.columns(2)

    with chart_col1:
        st.subheader("Category Distribution")
        cat_counts = df["category"].value_counts().rename_axis("Category").to_frame("Count")
        st.bar_chart(cat_counts)

    with chart_col2:
        st.subheader("Email Activity Over Time")
        df["date"] = pd.to_datetime(df["received_at"], errors="coerce").dt.date
        activity = (
            df.dropna(subset=["date"])
            .groupby("date")
            .size()
            .rename("Emails")
            .sort_index()
        )
        if not activity.empty:
            st.area_chart(activity)
        else:
            st.caption("Not enough date data for activity chart.")

    st.divider()
    col_urgent, col_recent = st.columns(2)

    with col_urgent:
        st.subheader("Urgent Emails (Critical & High)")
        urgent_list = [
            e for e in emails if e.get("urgency_level") in ("Critical", "High")
        ][:6]
        if not urgent_list:
            st.success("No Critical or High urgency emails right now.")
        else:
            for item in urgent_list:
                with st.container(border=True):
                    st.markdown(f"**{item['subject']}**")
                    st.caption(f"{item['sender']} • {item['received_at']}")
                    render_badges(item)
                    if item.get("urgency_reason"):
                        st.write(f"_{item['urgency_reason']}_")

    with col_recent:
        st.subheader("Recent Emails")
        for item in emails[:6]:
            with st.container(border=True):
                st.markdown(f"**{item['subject']}**")
                st.caption(f"{item['sender']} • {item['received_at']}")
                render_badges(item)
                if item.get("ai_summary"):
                    st.write(item["ai_summary"])
