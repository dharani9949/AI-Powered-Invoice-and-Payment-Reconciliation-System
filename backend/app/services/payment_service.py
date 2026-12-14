"""Payment CSV/Excel parsing, normalization, and validation service using Pandas."""

import re
import uuid
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pandas as pd
from sqlalchemy.orm import Session

from app.models.models import Payment
from app.schemas.schemas import PaymentRowError


COLUMN_ALIASES: Dict[str, Tuple[str, ...]] = {
    "transaction_id": ("transaction_id", "txn_id", "tx_id", "payment_id", "id", "reference_id", "trans_id"),
    "payment_date": ("payment_date", "date", "txn_date", "transaction_date", "paid_date", "settlement_date"),
    "vendor_name": (
        "vendor_name",
        "vendor",
        "beneficiary",
        "beneficiary_name",
        "payee",
        "supplier",
        "merchant",
        "counterparty",
    ),
    "invoice_reference": (
        "invoice_reference",
        "invoice_ref",
        "invoice_number",
        "invoice_no",
        "inv_no",
        "invoice_id",
        "reference",
        "memo",
    ),
    "transaction_amount": (
        "transaction_amount",
        "amount",
        "payment_amount",
        "paid_amount",
        "total_amount",
        "value",
    ),
    "currency": ("currency", "curr", "ccy"),
    "payment_status": ("payment_status", "status", "state"),
}


def _normalize_col_name(col: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(col).strip().lower()).strip("_")


def _map_columns(columns: List[str]) -> Dict[str, str]:
    normalized_to_raw = {_normalize_col_name(c): c for c in columns}
    mapping: Dict[str, str] = {}
    for canonical, aliases in COLUMN_ALIASES.items():
        for alias in aliases:
            if alias in normalized_to_raw:
                mapping[canonical] = normalized_to_raw[alias]
                break
    return mapping


def _parse_date_val(val) -> Optional[date]:
    if val is None or pd.isna(val):
        return None
    if isinstance(val, datetime):
        return val.date()
    if isinstance(val, date):
        return val
    text = str(val).strip()
    if not text:
        return None
    try:
        parsed = pd.to_datetime(text, errors="raise")
        return parsed.date()
    except Exception:
        return None


def _parse_amount_val(val) -> Optional[Decimal]:
    if val is None or pd.isna(val):
        return None
    if isinstance(val, (int, float, Decimal)):
        try:
            return Decimal(str(val)).quantize(Decimal("0.01"))
        except InvalidOperation:
            return None
    cleaned = re.sub(r"[^\d.,-]", "", str(val).strip())
    if not cleaned:
        return None
    if "," in cleaned and "." in cleaned:
        cleaned = cleaned.replace(",", "")
    elif "," in cleaned:
        parts = cleaned.split(",")
        cleaned = cleaned.replace(",", ".") if len(parts[-1]) == 2 else cleaned.replace(",", "")
    try:
        return Decimal(cleaned).quantize(Decimal("0.01"))
    except InvalidOperation:
        return None


def ingest_payment_file(
    db: Session,
    file_path: Path,
    original_filename: str,
) -> Tuple[str, int, List[Payment], int, List[PaymentRowError]]:
    """Parse CSV or Excel payment file, validate rows, and persist valid records."""
    ext = file_path.suffix.lower()
    if ext == ".csv":
        df = pd.read_csv(file_path, dtype=str, keep_default_na=True)
    elif ext in {".xlsx", ".xls"}:
        df = pd.read_excel(file_path, dtype=str)
    else:
        raise ValueError(f"Unsupported payment file format: {ext}")

    if df.empty:
        return str(uuid.uuid4()), 0, [], 0, [
            PaymentRowError(row_number=0, error="Uploaded payment file contains no rows.")
        ]

    col_map = _map_columns(list(df.columns))
    required_fields = ("transaction_id", "vendor_name", "transaction_amount")
    missing_cols = [f for f in required_fields if f not in col_map]
    if missing_cols:
        raise ValueError(
            f"Missing required column(s): {', '.join(missing_cols)}. "
            f"Found columns: {', '.join(map(str, df.columns))}"
        )

    batch_id = uuid.uuid4().hex[:12]
    imported: List[Payment] = []
    skipped = 0
    errors: List[PaymentRowError] = []

    existing_tx_ids = {row[0] for row in db.query(Payment.transaction_id).all()}
    seen_in_file = set()

    for idx, row in df.iterrows():
        row_num = int(idx) + 2  # Account for 1-based indexing + header row
        raw_tx = row.get(col_map["transaction_id"])
        tx_id = "" if pd.isna(raw_tx) else str(raw_tx).strip()

        raw_vendor = row.get(col_map["vendor_name"])
        vendor_name = "" if pd.isna(raw_vendor) else str(raw_vendor).strip()

        raw_amt = row.get(col_map["transaction_amount"])
        amount = _parse_amount_val(raw_amt)

        if not tx_id:
            errors.append(PaymentRowError(row_number=row_num, error="Missing transaction_id."))
            continue
        if not vendor_name:
            errors.append(
                PaymentRowError(row_number=row_num, transaction_id=tx_id, error="Missing vendor/beneficiary name.")
            )
            continue
        if amount is None or amount <= Decimal("0.00"):
            errors.append(
                PaymentRowError(
                    row_number=row_num,
                    transaction_id=tx_id,
                    error=f"Invalid transaction amount '{raw_amt}'. Must be greater than 0.",
                )
            )
            continue

        if tx_id in existing_tx_ids or tx_id in seen_in_file:
            skipped += 1
            errors.append(
                PaymentRowError(
                    row_number=row_num,
                    transaction_id=tx_id,
                    error="Duplicate transaction_id already exists; skipped.",
                )
            )
            continue

        payment_date = None
        if "payment_date" in col_map:
            raw_date = row.get(col_map["payment_date"])
            if not pd.isna(raw_date) and str(raw_date).strip():
                payment_date = _parse_date_val(raw_date)
                if payment_date is None:
                    errors.append(
                        PaymentRowError(
                            row_number=row_num,
                            transaction_id=tx_id,
                            error=f"Invalid payment_date '{raw_date}'.",
                        )
                    )
                    continue

        invoice_ref = None
        if "invoice_reference" in col_map:
            raw_ref = row.get(col_map["invoice_reference"])
            if not pd.isna(raw_ref):
                ref_clean = str(raw_ref).strip()
                if ref_clean and ref_clean.lower() not in {"nan", "none", "null", "n/a", "-"}:
                    invoice_ref = ref_clean

        currency = "USD"
        if "currency" in col_map:
            raw_curr = row.get(col_map["currency"])
            if not pd.isna(raw_curr) and str(raw_curr).strip():
                currency = str(raw_curr).strip().upper()[:10]

        payment_status = "completed"
        if "payment_status" in col_map:
            raw_status = row.get(col_map["payment_status"])
            if not pd.isna(raw_status) and str(raw_status).strip():
                payment_status = str(raw_status).strip().lower()[:50]

        payment = Payment(
            transaction_id=tx_id,
            payment_date=payment_date,
            vendor_name=vendor_name,
            invoice_reference=invoice_ref,
            transaction_amount=amount,
            currency=currency,
            payment_status=payment_status,
            source_filename=original_filename,
            batch_id=batch_id,
        )
        db.add(payment)
        imported.append(payment)
        seen_in_file.add(tx_id)

    db.flush()
    return batch_id, len(df), imported, skipped, errors
