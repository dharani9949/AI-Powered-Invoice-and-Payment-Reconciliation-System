"""Generate realistic synthetic invoices (PDF, PNG, JPG) and payment files (CSV, XLSX) for testing."""

from pathlib import Path
import pandas as pd
from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas


SAMPLE_DIR = Path(__file__).resolve().parent
INVOICES_DIR = SAMPLE_DIR / "invoices"
PAYMENTS_DIR = SAMPLE_DIR / "payments"


def _create_pdf_invoice(
    filepath: Path,
    invoice_number: str,
    vendor_name: str,
    invoice_date: str,
    due_date: str,
    subtotal: float,
    tax: float,
    total: float,
    currency: str = "USD",
    line_item: str = "Enterprise Software & Consulting Services",
) -> None:
    c = canvas.Canvas(str(filepath), pagesize=letter)
    c.setFont("Helvetica-Bold", 18)
    c.drawString(50, 750, vendor_name)
    c.setFont("Helvetica", 10)
    c.drawString(50, 732, "100 Commerce Way, Suite 400 · Synthetic Test Vendor")

    c.setFont("Helvetica-Bold", 14)
    c.drawString(420, 750, "INVOICE")
    c.setFont("Helvetica", 11)
    c.drawString(400, 725, f"Invoice Number: {invoice_number}")
    c.drawString(400, 708, f"Invoice Date: {invoice_date}")
    c.drawString(400, 691, f"Due Date: {due_date}")
    c.drawString(400, 674, f"Currency: {currency}")

    c.line(50, 650, 560, 650)
    c.setFont("Helvetica-Bold", 11)
    c.drawString(50, 630, f"Vendor: {vendor_name}")
    c.drawString(50, 610, "Bill To: ReconAI Demo Holdings LLC")

    c.setFont("Helvetica-Bold", 10)
    c.drawString(50, 570, "Description")
    c.drawString(460, 570, "Amount")
    c.line(50, 562, 560, 562)

    c.setFont("Helvetica", 10)
    c.drawString(50, 542, line_item)
    c.drawString(460, 542, f"${subtotal:,.2f}")

    c.line(350, 490, 560, 490)
    c.drawString(360, 470, f"Subtotal: ${subtotal:,.2f}")
    c.drawString(360, 452, f"Tax: ${tax:,.2f}")
    c.setFont("Helvetica-Bold", 12)
    c.drawString(360, 428, f"Total Amount: ${total:,.2f} {currency}")
    c.save()


def _create_image_invoice(
    filepath: Path,
    invoice_number: str,
    vendor_name: str,
    invoice_date: str,
    due_date: str,
    subtotal: float,
    tax: float,
    total: float,
    currency: str = "USD",
) -> None:
    img = Image.new("RGB", (1000, 1200), color="white")
    draw = ImageDraw.Draw(img)
    try:
        font_lg = ImageFont.truetype("arial.ttf", 34)
        font_md = ImageFont.truetype("arial.ttf", 24)
    except OSError:
        font_lg = ImageFont.load_default()
        font_md = ImageFont.load_default()

    draw.text((60, 60), vendor_name, fill="black", font=font_lg)
    draw.text((680, 60), "TAX INVOICE", fill="#1e293b", font=font_lg)
    draw.line([(60, 120), (940, 120)], fill="#334155", width=3)

    lines = [
        f"Vendor: {vendor_name}",
        f"Invoice Number: {invoice_number}",
        f"Invoice Date: {invoice_date}",
        f"Due Date: {due_date}",
        f"Currency: {currency}",
        "",
        "Description: Monthly Cloud & Managed Infrastructure",
        f"Subtotal: ${subtotal:,.2f}",
        f"Tax Amount: ${tax:,.2f}",
        f"Total Amount: ${total:,.2f} {currency}",
    ]
    y = 170
    for ln in lines:
        draw.text((60, y), ln, fill="black", font=font_md)
        y += 52

    img.save(str(filepath))


def generate_all_samples() -> None:
    INVOICES_DIR.mkdir(parents=True, exist_ok=True)
    PAYMENTS_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Exact Match (PDF)
    _create_pdf_invoice(
        INVOICES_DIR / "inv_1001_acme_cloud.pdf",
        "INV-2026-1001",
        "Acme Cloud Services Inc.",
        "2026-11-01",
        "2026-11-30",
        2000.00,
        200.00,
        2200.00,
    )

    # 2. Exact Match (PNG image for OCR testing)
    _create_image_invoice(
        INVOICES_DIR / "inv_1002_northwind.png",
        "INV-2026-1002",
        "Northwind Logistics LLC",
        "2026-11-03",
        "2026-12-03",
        1500.00,
        150.00,
        1650.00,
    )

    # 3. Partial Payment (PDF)
    _create_pdf_invoice(
        INVOICES_DIR / "inv_1003_bluepeak.pdf",
        "INV-2026-1003",
        "BluePeak Consulting Ltd",
        "2026-11-05",
        "2026-12-05",
        3636.36,
        363.64,
        4000.00,
    )

    # 4. Amount Mismatch (PDF)
    _create_pdf_invoice(
        INVOICES_DIR / "inv_1004_summit_hardware.pdf",
        "INV-2026-1004",
        "Summit Hardware Supply",
        "2026-11-06",
        "2026-12-06",
        1700.00,
        150.00,
        1850.00,
    )

    # 5. Vendor Mismatch (PDF)
    _create_pdf_invoice(
        INVOICES_DIR / "inv_1005_horizon_security.pdf",
        "INV-2026-1005",
        "Horizon Security Corp",
        "2026-11-08",
        "2026-12-08",
        1100.00,
        100.00,
        1200.00,
    )

    # 6. Duplicate Invoice (JPG image duplicating INV-2026-1001)
    _create_image_invoice(
        INVOICES_DIR / "inv_1001_duplicate.jpg",
        "INV-2026-1001",
        "Acme Cloud Services Inc.",
        "2026-11-01",
        "2026-11-30",
        2000.00,
        200.00,
        2200.00,
    )

    # 7. Unmatched Invoice (PDF)
    _create_pdf_invoice(
        INVOICES_DIR / "inv_1006_quantum_labs.pdf",
        "INV-2026-1006",
        "Quantum Data Labs",
        "2026-11-10",
        "2026-12-10",
        3100.00,
        0.00,
        3100.00,
    )

    # 8. Unreferenced Fuzzy Match -> Requires Manual Review (PDF)
    _create_pdf_invoice(
        INVOICES_DIR / "inv_1007_stellar_design.pdf",
        "INV-2026-1007",
        "Stellar Design Studio",
        "2026-11-12",
        "2026-12-12",
        850.00,
        100.00,
        950.00,
    )

    # Payment CSV & Excel datasets
    payment_rows = [
        {
            "transaction_id": "TXN-8001",
            "payment_date": "2026-11-14",
            "vendor_name": "Acme Cloud Services",
            "invoice_reference": "INV-2026-1001",
            "transaction_amount": 2200.00,
            "currency": "USD",
            "payment_status": "completed",
        },
        {
            "transaction_id": "TXN-8002",
            "payment_date": "2026-11-15",
            "vendor_name": "Northwind Logistics",
            "invoice_reference": "INV-2026-1002",
            "transaction_amount": 1650.00,
            "currency": "USD",
            "payment_status": "completed",
        },
        {
            "transaction_id": "TXN-8003",
            "payment_date": "2026-11-18",
            "vendor_name": "BluePeak Consulting",
            "invoice_reference": "INV-2026-1003",
            "transaction_amount": 2500.00,
            "currency": "USD",
            "payment_status": "completed",
        },
        {
            "transaction_id": "TXN-8004",
            "payment_date": "2026-11-19",
            "vendor_name": "Summit Hardware Supply Co",
            "invoice_reference": "INV-2026-1004",
            "transaction_amount": 1800.00,
            "currency": "USD",
            "payment_status": "completed",
        },
        {
            "transaction_id": "TXN-8005",
            "payment_date": "2026-11-20",
            "vendor_name": "Apex Facility Cleaners",
            "invoice_reference": "INV-2026-1005",
            "transaction_amount": 1200.00,
            "currency": "USD",
            "payment_status": "completed",
        },
        {
            "transaction_id": "TXN-8006",
            "payment_date": "2026-11-21",
            "vendor_name": "Stellar Design Studio LLC",
            "invoice_reference": "",
            "transaction_amount": 950.00,
            "currency": "USD",
            "payment_status": "completed",
        },
    ]

    df = pd.DataFrame(payment_rows)
    df.to_csv(PAYMENTS_DIR / "sample_payments.csv", index=False)
    df.to_excel(PAYMENTS_DIR / "sample_payments.xlsx", index=False)

    # Validation test CSV with bad rows
    bad_rows = [
        {
            "transaction_id": "TXN-9001",
            "payment_date": "2026-11-22",
            "vendor_name": "Valid Corp",
            "invoice_reference": "INV-9999",
            "transaction_amount": 500.00,
            "payment_status": "completed",
        },
        {
            "transaction_id": "",
            "payment_date": "2026-11-22",
            "vendor_name": "Missing TX ID Corp",
            "invoice_reference": "INV-9998",
            "transaction_amount": 100.00,
            "payment_status": "completed",
        },
        {
            "transaction_id": "TXN-9002",
            "payment_date": "2026-11-22",
            "vendor_name": "Negative Amount Corp",
            "invoice_reference": "INV-9997",
            "transaction_amount": -50.00,
            "payment_status": "completed",
        },
    ]
    pd.DataFrame(bad_rows).to_csv(PAYMENTS_DIR / "payments_with_validation_errors.csv", index=False)


if __name__ == "__main__":
    generate_all_samples()
    print(f"Synthetic sample data generated under {SAMPLE_DIR}")
