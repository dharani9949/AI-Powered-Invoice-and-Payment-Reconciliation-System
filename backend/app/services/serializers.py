"""Shared serialization helpers for ORM models to Pydantic responses."""

import json
from typing import Any, Dict, List

from app.models.models import Invoice, ProcessingHistory, ReconciliationResult
from app.schemas.schemas import (
    InvoiceResponse,
    ProcessingHistoryResponse,
    ReconciliationResultResponse,
)


def _load_json_list(raw: str | None) -> List[Any]:
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, list) else []
    except json.JSONDecodeError:
        return []


def _load_json_dict(raw: str | None) -> Dict[str, Any] | None:
    if not raw:
        return None
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        return None


def serialize_invoice(inv: Invoice) -> InvoiceResponse:
    return InvoiceResponse(
        id=inv.id,
        invoice_number=inv.invoice_number,
        vendor_name=inv.vendor_name,
        invoice_date=inv.invoice_date,
        due_date=inv.due_date,
        total_amount=float(inv.total_amount),
        tax_amount=float(inv.tax_amount or 0),
        currency=inv.currency,
        original_filename=inv.original_filename,
        file_type=inv.file_type,
        ocr_raw_text=inv.ocr_raw_text,
        ocr_confidence=inv.ocr_confidence,
        ocr_engine=inv.ocr_engine,
        extraction_warnings=_load_json_list(inv.extraction_warnings),
        is_verified=inv.is_verified,
        status=inv.status,
        created_at=inv.created_at,
        updated_at=inv.updated_at,
    )


def serialize_reconciliation_result(res: ReconciliationResult) -> ReconciliationResultResponse:
    payment = res.payment
    return ReconciliationResultResponse(
        id=res.id,
        run_id=res.run_id,
        invoice_id=res.invoice_id,
        payment_id=res.payment_id,
        matched_payment_ids=_load_json_list(res.matched_payment_ids),
        invoice_number=res.invoice_number,
        vendor_name=res.vendor_name,
        invoice_amount=float(res.invoice_amount),
        payment_amount=float(res.payment_amount),
        difference_amount=float(res.difference_amount),
        match_status=res.match_status,
        match_confidence=res.match_confidence,
        vendor_similarity=res.vendor_similarity,
        reason=res.reason,
        explanation_details=_load_json_list(res.explanation_details),
        recommended_action=res.recommended_action,
        review_status=res.review_status,
        reviewed_by=res.reviewed_by,
        review_notes=res.review_notes,
        reviewed_at=res.reviewed_at,
        created_at=res.created_at,
        updated_at=res.updated_at,
        payment_transaction_id=payment.transaction_id if payment else None,
        payment_vendor_name=payment.vendor_name if payment else None,
        payment_date=payment.payment_date if payment else None,
    )


def serialize_history(item: ProcessingHistory) -> ProcessingHistoryResponse:
    return ProcessingHistoryResponse(
        id=item.id,
        event_type=item.event_type,
        entity_type=item.entity_type,
        entity_id=item.entity_id,
        filename=item.filename,
        status=item.status,
        summary=item.summary,
        details=_load_json_dict(item.details),
        created_at=item.created_at,
    )
