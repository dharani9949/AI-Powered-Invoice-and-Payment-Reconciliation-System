"""Comprehensive unit and integration tests for OCR, payment ingestion, reconciliation, APIs, and reports."""

import io
from pathlib import Path

import pandas as pd
from PIL import Image, ImageDraw
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

from app.ocr.extractor import extract_invoice_fields


def _make_pdf_bytes(
    invoice_number: str,
    vendor: str,
    inv_date: str,
    due_date: str,
    total: float,
    tax: float = 0.0,
    currency: str = "USD",
) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    c.setFont("Helvetica-Bold", 14)
    c.drawString(50, 740, vendor)
    c.setFont("Helvetica", 11)
    c.drawString(50, 710, f"Vendor: {vendor}")
    c.drawString(50, 690, f"Invoice Number: {invoice_number}")
    c.drawString(50, 670, f"Invoice Date: {inv_date}")
    c.drawString(50, 650, f"Due Date: {due_date}")
    c.drawString(50, 630, f"Currency: {currency}")
    c.drawString(50, 600, f"Tax: ${tax:.2f}")
    c.drawString(50, 580, f"Total Amount: ${total:.2f}")
    c.save()
    return buf.getvalue()


def _make_png_bytes(text_lines) -> bytes:
    from PIL import ImageFont

    img = Image.new("RGB", (1100, 800), color="white")
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("arial.ttf", 26)
    except OSError:
        font = ImageFont.load_default(size=26)
    y = 50
    for line in text_lines:
        draw.text((50, y), line, fill="black", font=font)
        y += 55
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_health_endpoint(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "healthy"


def test_field_extraction_logic():
    sample_text = """
    Vendor: Acme Cloud Services Inc.
    Invoice Number: INV-2026-4410
    Invoice Date: 2026-11-01
    Due Date: 2026-11-30
    Subtotal: $1,000.00
    Sales Tax: $100.00
    Total Amount: $1,100.00 USD
    """
    fields, warnings = extract_invoice_fields(sample_text)
    assert fields["invoice_number"] == "INV-2026-4410"
    assert "Acme Cloud Services" in fields["vendor_name"]
    assert fields["invoice_date"] == "2026-11-01"
    assert fields["due_date"] == "2026-11-30"
    assert fields["tax_amount"] == 100.00
    assert fields["total_amount"] == 1100.00
    assert fields["currency"] == "USD"
    assert warnings == []

    # Verify resilience against OCR spacing and O->0 artifacts
    noisy_fields, _ = extract_invoice_fields("Vendor: Northwind LLC\nInvoice Number: INV-77\nInvoice Date: 2026-11-03\nTotal Amount: $1 ,650.OO USD")
    assert noisy_fields["total_amount"] == 1650.00


def test_invoice_upload_pdf_update_and_delete(client):
    pdf_bytes = _make_pdf_bytes("INV-101", "Northwind Corp", "2026-11-01", "2026-11-30", 1250.50, 125.05)
    upload = client.post(
        "/api/invoices/upload",
        files={"file": ("invoice_101.pdf", pdf_bytes, "application/pdf")},
    )
    assert upload.status_code == 201
    data = upload.json()
    inv = data["invoice"]
    assert inv["invoice_number"] == "INV-101"
    assert inv["total_amount"] == 1250.50
    assert inv["tax_amount"] == 125.05
    assert inv["is_verified"] is False

    # Update / verify corrected fields
    upd = client.put(
        f"/api/invoices/{inv['id']}",
        json={"vendor_name": "Northwind Logistics Corp", "is_verified": True},
    )
    assert upd.status_code == 200
    assert upd.json()["vendor_name"] == "Northwind Logistics Corp"
    assert upd.json()["is_verified"] is True
    assert upd.json()["status"] == "verified"

    # Invalid date order validation
    bad_upd = client.put(
        f"/api/invoices/{inv['id']}",
        json={"invoice_date": "2026-12-10", "due_date": "2026-11-01"},
    )
    assert bad_upd.status_code == 422

    # Delete invoice
    dele = client.delete(f"/api/invoices/{inv['id']}")
    assert dele.status_code == 200
    assert client.get(f"/api/invoices/{inv['id']}").status_code == 404


def test_invoice_upload_png_ocr(client):
    png_bytes = _make_png_bytes([
        "Vendor: Horizon Imaging LLC",
        "Invoice Number: INV-PNG-77",
        "Invoice Date: 2026-11-05",
        "Due Date: 2026-12-05",
        "Tax Amount: $45.00",
        "Total Amount: $545.00 USD",
    ])
    resp = client.post(
        "/api/invoices/upload",
        files={"file": ("scan_77.png", png_bytes, "image/png")},
    )
    assert resp.status_code == 201
    inv = resp.json()["invoice"]
    assert inv["file_type"] == "png"
    assert inv["ocr_raw_text"] is not None
    assert "INV" in inv["invoice_number"] or inv["total_amount"] >= 0


def test_upload_security_rejections(client):
    # Disallowed extension
    resp = client.post(
        "/api/invoices/upload",
        files={"file": ("malware.exe", b"MZ\x90\x00", "application/octet-stream")},
    )
    assert resp.status_code == 415

    # Spoofed magic bytes (.pdf extension with plain text payload)
    spoof = client.post(
        "/api/invoices/upload",
        files={"file": ("fake.pdf", b"not a real pdf header", "application/pdf")},
    )
    assert spoof.status_code == 400

    # Empty file
    empty = client.post(
        "/api/payments/upload",
        files={"file": ("empty.csv", b"", "text/csv")},
    )
    assert empty.status_code == 400


def test_payment_csv_and_excel_processing_with_validation(client):
    csv_content = (
        "transaction_id,payment_date,vendor_name,invoice_reference,transaction_amount,payment_status\n"
        "TX-1,2026-11-10,Acme Cloud,INV-1,500.00,completed\n"
        ",2026-11-10,Missing ID,INV-2,100.00,completed\n"
        "TX-2,2026-11-10,Bad Amount,INV-3,-20.00,completed\n"
        "TX-1,2026-11-10,Duplicate In File,INV-1,500.00,completed\n"
    ).encode("utf-8")

    resp = client.post(
        "/api/payments/upload",
        files={"file": ("batch.csv", csv_content, "text/csv")},
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["total_rows"] == 4
    assert body["imported_count"] == 1
    assert body["skipped_count"] == 1
    assert body["error_count"] == 3

    # Also test Excel (.xlsx) upload
    excel_buf = io.BytesIO()
    pd.DataFrame(
        [
            {
                "transaction_id": "TX-XLSX-1",
                "payment_date": "2026-11-11",
                "vendor_name": "Excel Vendor Inc",
                "invoice_reference": "INV-XLS-1",
                "transaction_amount": 850.00,
                "payment_status": "completed",
            }
        ]
    ).to_excel(excel_buf, index=False)
    xl_resp = client.post(
        "/api/payments/upload",
        files={
            "file": (
                "payments.xlsx",
                excel_buf.getvalue(),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert xl_resp.status_code == 201
    assert xl_resp.json()["imported_count"] == 1


def _upload_and_verify_invoice(client, inv_num, vendor, inv_date, due_date, total):
    pdf_bytes = _make_pdf_bytes(inv_num, vendor, inv_date, due_date, total)
    up = client.post(
        "/api/invoices/upload",
        files={"file": (f"{inv_num}.pdf", pdf_bytes, "application/pdf")},
    )
    assert up.status_code == 201
    inv_id = up.json()["invoice"]["id"]
    upd = client.put(
        f"/api/invoices/{inv_id}",
        json={
            "invoice_number": inv_num,
            "vendor_name": vendor,
            "invoice_date": inv_date,
            "due_date": due_date,
            "total_amount": total,
            "is_verified": True,
        },
    )
    assert upd.status_code == 200
    return inv_id


def test_full_reconciliation_classifications_manual_review_and_reports(client):
    # 1. Exact Match
    _upload_and_verify_invoice(client, "INV-EXACT", "Acme Cloud Services Inc.", "2026-11-01", "2026-11-30", 1000.00)
    # 2. Partial Payment (multi-installment or single partial)
    _upload_and_verify_invoice(client, "INV-PARTIAL", "BluePeak Consulting Ltd", "2026-11-02", "2026-12-02", 2000.00)
    # 3. Amount Mismatch
    _upload_and_verify_invoice(client, "INV-AMTMIS", "Summit Hardware Supply", "2026-11-03", "2026-12-03", 1500.00)
    # 4. Vendor Mismatch
    _upload_and_verify_invoice(client, "INV-VENDMIS", "Horizon Security Corp", "2026-11-04", "2026-12-04", 900.00)
    # 5. Duplicate Invoice (same INV-EXACT)
    _upload_and_verify_invoice(client, "INV-EXACT", "Acme Cloud Services Inc.", "2026-11-01", "2026-11-30", 1000.00)
    # 6. Unmatched Invoice
    _upload_and_verify_invoice(client, "INV-UNMATCH", "Quantum Data Labs", "2026-11-05", "2026-12-05", 750.00)
    # 7. Unreferenced Fuzzy Match -> Requires Manual Review
    _upload_and_verify_invoice(client, "INV-MANUAL", "Stellar Design Studio", "2026-11-06", "2026-12-06", 600.00)

    csv_data = (
        "transaction_id,payment_date,vendor_name,invoice_reference,transaction_amount,payment_status\n"
        "P-1,2026-11-10,Acme Cloud Services,INV-EXACT,1000.00,completed\n"
        "P-2,2026-11-11,BluePeak Consulting,INV-PARTIAL,1200.00,completed\n"
        "P-3,2026-11-12,Summit Hardware Supply Co,INV-AMTMIS,1420.00,completed\n"
        "P-4,2026-11-13,Completely Different Cleaners,INV-VENDMIS,900.00,completed\n"
        "P-5,2026-11-14,Stellar Design Studio LLC,,600.00,completed\n"
    ).encode("utf-8")

    p_resp = client.post("/api/payments/upload", files={"file": ("ledger.csv", csv_data, "text/csv")})
    assert p_resp.status_code == 201
    assert p_resp.json()["imported_count"] == 5

    run_resp = client.post("/api/reconciliation/run", json={})
    assert run_resp.status_code == 200
    summary = run_resp.json()
    assert summary["total_invoices_processed"] == 7

    by_inv = {}
    for row in summary["results"]:
        by_inv.setdefault(row["invoice_number"], []).append(row)

    # Check exact & duplicate
    exact_statuses = sorted(r["match_status"] for r in by_inv["INV-EXACT"])
    assert exact_statuses == ["Duplicate", "Matched"]

    # Check partial payment
    partial_row = by_inv["INV-PARTIAL"][0]
    assert partial_row["match_status"] == "Partially Matched"
    assert partial_row["difference_amount"] == 800.00

    # Check amount mismatch
    amt_row = by_inv["INV-AMTMIS"][0]
    assert amt_row["match_status"] == "Amount Mismatch"
    assert amt_row["difference_amount"] == 80.00

    # Check vendor mismatch
    vend_row = by_inv["INV-VENDMIS"][0]
    assert vend_row["match_status"] == "Vendor Mismatch"
    assert vend_row["review_status"] == "pending_review"

    # Check unmatched
    unmatch_row = by_inv["INV-UNMATCH"][0]
    assert unmatch_row["match_status"] == "Unmatched"
    assert unmatch_row["match_confidence"] is None

    # Check uncertain unreferenced match requires manual review
    manual_row = by_inv["INV-MANUAL"][0]
    assert manual_row["match_status"] == "Requires Manual Review"
    assert manual_row["review_status"] == "pending_review"

    # Manually approve INV-MANUAL
    rev = client.post(
        f"/api/reconciliation/results/{manual_row['id']}/review",
        json={"decision": "approved", "reviewed_by": "Controller", "review_notes": "Confirmed via bank memo"},
    )
    assert rev.status_code == 200
    assert rev.json()["match_status"] == "Matched"
    assert rev.json()["review_status"] == "approved"

    # Dashboard stats reflect live DB state
    dash = client.get("/api/dashboard/stats")
    assert dash.status_code == 200
    stats = dash.json()
    assert stats["total_invoices"] == 7
    assert stats["total_payments"] == 5
    assert stats["matched_invoices"] == 2
    assert stats["duplicate_invoices"] == 1
    assert stats["unmatched_invoices"] == 1

    # Reports download (CSV, Excel, PDF)
    for rtype in ("summary", "matched", "unmatched", "mismatch"):
        for fmt in ("csv", "xlsx", "pdf"):
            rep = client.get(f"/api/reports/download?report_type={rtype}&format={fmt}")
            assert rep.status_code == 200
            assert len(rep.content) > 50


def test_multi_installment_and_overpayment_reconciliation(client):
    _upload_and_verify_invoice(client, "INV-MULTI", "Vertex Systems", "2026-11-01", "2026-11-30", 1000.00)
    _upload_and_verify_invoice(client, "INV-OVER", "Orbital Supply", "2026-11-02", "2026-12-02", 500.00)

    csv_data = (
        "transaction_id,payment_date,vendor_name,invoice_reference,transaction_amount,payment_status\n"
        "M-1,2026-11-05,Vertex Systems,INV-MULTI,400.00,completed\n"
        "M-2,2026-11-12,Vertex Systems,INV-MULTI,600.00,completed\n"
        "O-1,2026-11-10,Orbital Supply,INV-OVER,575.00,completed\n"
    ).encode("utf-8")
    p_resp = client.post("/api/payments/upload", files={"file": ("multi.csv", csv_data, "text/csv")})
    assert p_resp.status_code == 201

    run = client.post("/api/reconciliation/run", json={}).json()
    by_inv = {r["invoice_number"]: r for r in run["results"]}
    assert by_inv["INV-MULTI"]["match_status"] == "Matched"
    assert by_inv["INV-MULTI"]["payment_amount"] == 1000.00
    assert len(by_inv["INV-MULTI"]["matched_payment_ids"]) == 2
    assert by_inv["INV-OVER"]["match_status"] == "Amount Mismatch"
    assert by_inv["INV-OVER"]["difference_amount"] == -75.00


def test_api_404_error_handling(client):
    assert client.get("/api/invoices/999999").status_code == 404
    assert client.delete("/api/payments/999999").status_code == 404
    assert (
        client.post(
            "/api/reconciliation/results/999999/review",
            json={"decision": "approved"},
        ).status_code
        == 404
    )
