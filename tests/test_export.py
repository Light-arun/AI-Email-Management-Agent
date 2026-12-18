"""Tests for Pandas DataFrame and Excel (.xlsx) export."""

from io import BytesIO

import openpyxl

from src.services.export_service import EXPORT_COLUMNS, build_export_dataframe, export_emails_to_excel_bytes


def test_export_emails_to_excel_bytes_produces_valid_xlsx():
    sample = [
        {
            "sender": "Carol",
            "sender_email": "carol@example.com",
            "subject": "Budget Approval",
            "received_at": "2026-12-18 10:00:00",
            "category": "Finance",
            "urgency_level": "High",
            "ai_summary": "Requests approval for Q1 budget.",
            "reply_status": "draft",
        }
    ]

    df = build_export_dataframe(sample)
    assert list(df.columns) == EXPORT_COLUMNS
    assert len(df) == 1

    xlsx_bytes = export_emails_to_excel_bytes(sample)
    wb = openpyxl.load_workbook(BytesIO(xlsx_bytes))
    assert "Email Report" in wb.sheetnames
    ws = wb["Email Report"]
    headers = [cell.value for cell in ws[1]]
    assert headers == EXPORT_COLUMNS
    assert ws.cell(row=2, column=2).value == "Budget Approval"
    assert ws.cell(row=2, column=4).value == "Finance"
