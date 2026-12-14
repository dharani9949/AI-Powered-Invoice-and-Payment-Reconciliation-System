"""Report generation module supporting CSV, Excel (.xlsx), and PDF exports."""

import io
from datetime import datetime, timezone
from typing import List, Optional, Tuple

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import landscape, letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session

from app.models.models import ReconciliationResult


REPORT_TITLES = {
    "summary": "Reconciliation Summary Report",
    "matched": "Matched Transactions Report",
    "unmatched": "Unmatched Invoices Report",
    "mismatch": "Mismatch & Exception Report",
}


def filter_results_for_report(
    db: Session,
    report_type: str,
) -> List[ReconciliationResult]:
    query = db.query(ReconciliationResult).order_by(ReconciliationResult.id.asc())
    if report_type == "matched":
        query = query.filter(ReconciliationResult.match_status == "Matched")
    elif report_type == "unmatched":
        query = query.filter(ReconciliationResult.match_status == "Unmatched")
    elif report_type == "mismatch":
        query = query.filter(
            ReconciliationResult.match_status.in_(
                ["Partially Matched", "Amount Mismatch", "Vendor Mismatch", "Duplicate", "Requires Manual Review"]
            )
        )
    return query.all()


def _results_to_dataframe(results: List[ReconciliationResult]) -> pd.DataFrame:
    rows = []
    for r in results:
        rows.append(
            {
                "Invoice Number": r.invoice_number,
                "Vendor Name": r.vendor_name,
                "Invoice Amount": float(r.invoice_amount),
                "Payment Amount": float(r.payment_amount),
                "Difference": float(r.difference_amount),
                "Match Status": r.match_status,
                "Confidence (%)": r.match_confidence if r.match_confidence is not None else "N/A",
                "Vendor Similarity (%)": r.vendor_similarity if r.vendor_similarity is not None else "N/A",
                "Review Status": r.review_status,
                "Reason": r.reason,
                "Recommended Action": r.recommended_action,
                "Reviewed By": r.reviewed_by or "",
            }
        )
    if not rows:
        return pd.DataFrame(
            columns=[
                "Invoice Number",
                "Vendor Name",
                "Invoice Amount",
                "Payment Amount",
                "Difference",
                "Match Status",
                "Confidence (%)",
                "Vendor Similarity (%)",
                "Review Status",
                "Reason",
                "Recommended Action",
                "Reviewed By",
            ]
        )
    return pd.DataFrame(rows)


def generate_report_bytes(
    db: Session,
    report_type: str,
    file_format: str,
) -> Tuple[bytes, str, str]:
    """Generate downloadable report bytes, media_type, and filename."""
    rtype = report_type.lower().strip()
    fmt = file_format.lower().strip()
    if rtype not in REPORT_TITLES:
        raise ValueError(f"Unsupported report type '{report_type}'.")
    if fmt not in {"csv", "xlsx", "pdf"}:
        raise ValueError(f"Unsupported export format '{file_format}'.")

    results = filter_results_for_report(db, rtype)
    df = _results_to_dataframe(results)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    filename = f"reconciliation_{rtype}_{timestamp}.{fmt}"

    if fmt == "csv":
        csv_bytes = df.to_csv(index=False).encode("utf-8")
        return csv_bytes, "text/csv", filename

    if fmt == "xlsx":
        buf = io.BytesIO()
        with pd.ExcelWriter(buf, engine="openpyxl") as writer:
            df.to_excel(writer, index=False, sheet_name=REPORT_TITLES[rtype][:31])
            # Add summary sheet if summary report
            if rtype == "summary":
                summary_rows = [
                    {"Metric": "Total Records", "Value": len(results)},
                    {"Metric": "Total Invoice Amount", "Value": round(sum(float(r.invoice_amount) for r in results), 2)},
                    {"Metric": "Total Payment Amount", "Value": round(sum(float(r.payment_amount) for r in results), 2)},
                    {
                        "Metric": "Matched Count",
                        "Value": sum(1 for r in results if r.match_status == "Matched"),
                    },
                    {
                        "Metric": "Unmatched Count",
                        "Value": sum(1 for r in results if r.match_status == "Unmatched"),
                    },
                    {
                        "Metric": "Exceptions / Mismatches",
                        "Value": sum(
                            1 for r in results if r.match_status not in {"Matched", "Unmatched"}
                        ),
                    },
                ]
                pd.DataFrame(summary_rows).to_excel(writer, index=False, sheet_name="Overview")
        buf.seek(0)
        return (
            buf.getvalue(),
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            filename,
        )

    # PDF generation using ReportLab
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(letter), leftMargin=24, rightMargin=24, topMargin=28, bottomMargin=28)
    styles = getSampleStyleSheet()
    elements = [
        Paragraph(f"<b>{REPORT_TITLES[rtype]}</b>", styles["Title"]),
        Paragraph(
            f"Generated UTC: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')} | Total Rows: {len(results)}",
            styles["Normal"],
        ),
        Spacer(1, 14),
    ]

    if not results:
        elements.append(Paragraph("No reconciliation records matched this report filter.", styles["Normal"]))
    else:
        table_data = [
            ["Invoice #", "Vendor", "Inv Amt", "Paid Amt", "Diff", "Status", "Conf %", "Reason"]
        ]
        for r in results:
            conf_str = f"{r.match_confidence:.1f}%" if r.match_confidence is not None else "N/A"
            reason_short = (r.reason[:75] + "...") if len(r.reason) > 78 else r.reason
            table_data.append(
                [
                    r.invoice_number[:20],
                    r.vendor_name[:24],
                    f"{float(r.invoice_amount):,.2f}",
                    f"{float(r.payment_amount):,.2f}",
                    f"{float(r.difference_amount):,.2f}",
                    r.match_status,
                    conf_str,
                    reason_short,
                ]
            )

        tbl = Table(table_data, colWidths=[72, 110, 62, 62, 58, 95, 48, 225], repeatRows=1)
        tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        elements.append(tbl)

    doc.build(elements)
    buf.seek(0)
    return buf.getvalue(), "application/pdf", filename
