"""Reports & Excel Export page using Pandas and OpenPyXL."""

from datetime import datetime

import streamlit as st

from src.config import CATEGORIES, URGENCY_LEVELS
from src.database.repository import EmailRepository
from src.services.export_service import build_export_dataframe, export_emails_to_excel_bytes


def render_reports_export(repo: EmailRepository) -> None:
    """Render email report preview and Excel (.xlsx) download."""
    st.title("Reports & Excel Export")
    st.caption("Filter your analyzed emails and export a formatted Excel (.xlsx) report.")

    c1, c2, c3 = st.columns(3)
    category = c1.selectbox("Filter by Category", ["All"] + CATEGORIES)
    urgency = c2.selectbox("Filter by Urgency", ["All"] + URGENCY_LEVELS)
    search = c3.text_input("Keyword Filter", placeholder="Optional search term...")

    emails = repo.list_emails(
        search=search,
        category=category,
        urgency=urgency,
        limit=1000,
    )

    df = build_export_dataframe(emails)
    st.metric("Rows Ready for Export", len(df))

    if df.empty:
        st.info("No emails match the selected filters.")
        return

    st.dataframe(df, use_container_width=True, hide_index=True)

    excel_bytes = export_emails_to_excel_bytes(emails)
    filename = f"ai_email_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"

    st.download_button(
        label="Download Excel Report (.xlsx)",
        data=excel_bytes,
        file_name=filename,
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        type="primary",
    )
