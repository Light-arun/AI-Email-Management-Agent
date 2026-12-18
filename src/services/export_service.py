"""Excel (.xlsx) export service using Pandas and OpenPyXL."""

from io import BytesIO
from typing import Any

import pandas as pd


EXPORT_COLUMNS = [
    "Sender",
    "Subject",
    "Date",
    "Category",
    "Urgency",
    "AI Summary",
    "Reply Status",
]


def build_export_dataframe(emails: list[dict[str, Any]]) -> pd.DataFrame:
    """Transform email records into a clean Pandas DataFrame for reporting and Excel export."""
    if not emails:
        return pd.DataFrame(columns=EXPORT_COLUMNS)

    rows = []
    for item in emails:
        sender_display = item.get("sender", "")
        sender_email = item.get("sender_email", "")
        if sender_email and sender_email not in sender_display:
            sender_full = f"{sender_display} <{sender_email}>"
        else:
            sender_full = sender_display or sender_email

        rows.append(
            {
                "Sender": sender_full,
                "Subject": item.get("subject", "(No Subject)"),
                "Date": item.get("received_at", ""),
                "Category": item.get("category", "Other"),
                "Urgency": item.get("urgency_level", "Low"),
                "AI Summary": item.get("ai_summary", ""),
                "Reply Status": item.get("reply_status", "No Reply"),
            }
        )

    return pd.DataFrame(rows, columns=EXPORT_COLUMNS)


def export_emails_to_excel_bytes(emails: list[dict[str, Any]]) -> bytes:
    """Generate an Excel (.xlsx) file in memory with formatted column widths."""
    df = build_export_dataframe(emails)
    output = BytesIO()

    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Email Report")
        worksheet = writer.sheets["Email Report"]

        # Auto-fit column widths with sensible caps
        for col_idx, col_name in enumerate(df.columns, start=1):
            max_len = len(str(col_name))
            if not df.empty:
                series_max = df[col_name].astype(str).map(len).max()
                if pd.notna(series_max):
                    max_len = max(max_len, int(series_max))
            adjusted_width = min(max(max_len + 4, 14), 55)
            col_letter = worksheet.cell(row=1, column=col_idx).column_letter
            worksheet.column_dimensions[col_letter].width = adjusted_width

    output.seek(0)
    return output.getvalue()
