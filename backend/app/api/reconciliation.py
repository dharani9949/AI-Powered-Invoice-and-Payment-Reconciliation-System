"""Reconciliation execution, filtering, sorting, and manual review API routes."""

from datetime import datetime, timezone
from typing import Dict, List, Optional

from fastapi import APIRouter, Body, Depends, HTTPException, Query, status
from sqlalchemy import asc, desc, or_
from sqlalchemy.orm import Session, joinedload

from app.db.database import get_db
from app.models.models import Invoice, ReconciliationResult
from app.reconciliation.engine import run_reconciliation_engine
from app.schemas.schemas import (
    ReconciliationResultResponse,
    ReconciliationReviewRequest,
    ReconciliationRunRequest,
    ReconciliationRunSummary,
)
from app.services.history_service import log_history
from app.services.serializers import serialize_reconciliation_result


router = APIRouter(prefix="/api/reconciliation", tags=["Reconciliation"])


@router.post("/run", response_model=ReconciliationRunSummary)
def execute_reconciliation(
    payload: Optional[ReconciliationRunRequest] = Body(default=None),
    db: Session = Depends(get_db),
):
    """Run the AI-assisted reconciliation engine across all stored invoices and payments."""
    rules = payload.rules if payload else None
    run_id, results = run_reconciliation_engine(db, rules=rules)

    breakdown: Dict[str, int] = {}
    total_inv = 0.0
    total_rec = 0.0
    for r in results:
        breakdown[r.match_status] = breakdown.get(r.match_status, 0) + 1
        total_inv += float(r.invoice_amount)
        if r.match_status in {"Matched", "Partially Matched"}:
            total_rec += float(r.payment_amount)

    log_history(
        db,
        event_type="reconciliation_run",
        entity_type="reconciliation_run",
        entity_id=run_id,
        status="success",
        summary=f"Reconciliation run {run_id}: processed {len(results)} invoices ({breakdown.get('Matched', 0)} matched).",
        details={"breakdown": breakdown, "total_invoice_amount": round(total_inv, 2)},
    )
    db.commit()

    enriched = (
        db.query(ReconciliationResult)
        .options(joinedload(ReconciliationResult.payment))
        .filter(ReconciliationResult.run_id == run_id)
        .order_by(ReconciliationResult.id.asc())
        .all()
    )

    return ReconciliationRunSummary(
        run_id=run_id,
        total_invoices_processed=len(enriched),
        status_breakdown=breakdown,
        total_invoice_amount=round(total_inv, 2),
        total_reconciled_amount=round(total_rec, 2),
        results=[serialize_reconciliation_result(r) for r in enriched],
    )


@router.get("/results", response_model=List[ReconciliationResultResponse])
def get_reconciliation_results(
    match_status: Optional[str] = Query(default=None),
    review_status: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    sort_by: str = Query(default="created_at"),
    sort_order: str = Query(default="desc"),
    db: Session = Depends(get_db),
):
    query = db.query(ReconciliationResult).options(joinedload(ReconciliationResult.payment))

    if match_status and match_status != "all":
        query = query.filter(ReconciliationResult.match_status == match_status)
    if review_status and review_status != "all":
        query = query.filter(ReconciliationResult.review_status == review_status)
    if search:
        like = f"%{search.strip()}%"
        query = query.filter(
            or_(
                ReconciliationResult.invoice_number.ilike(like),
                ReconciliationResult.vendor_name.ilike(like),
                ReconciliationResult.reason.ilike(like),
            )
        )

    sort_columns = {
        "invoice_number": ReconciliationResult.invoice_number,
        "vendor_name": ReconciliationResult.vendor_name,
        "invoice_amount": ReconciliationResult.invoice_amount,
        "payment_amount": ReconciliationResult.payment_amount,
        "difference_amount": ReconciliationResult.difference_amount,
        "match_status": ReconciliationResult.match_status,
        "match_confidence": ReconciliationResult.match_confidence,
        "created_at": ReconciliationResult.id,
    }
    col = sort_columns.get(sort_by, ReconciliationResult.id)
    order_fn = asc if sort_order.lower() == "asc" else desc
    rows = query.order_by(order_fn(col)).all()
    return [serialize_reconciliation_result(r) for r in rows]


@router.post("/results/{result_id}/review", response_model=ReconciliationResultResponse)
def review_reconciliation_result(
    result_id: int,
    payload: ReconciliationReviewRequest,
    db: Session = Depends(get_db),
):
    """Manually approve or reject an uncertain or mismatched reconciliation record."""
    res = (
        db.query(ReconciliationResult)
        .options(joinedload(ReconciliationResult.payment))
        .filter(ReconciliationResult.id == result_id)
        .first()
    )
    if not res:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reconciliation result not found.")

    res.review_status = payload.decision
    res.reviewed_by = payload.reviewed_by.strip()
    res.review_notes = payload.review_notes
    res.reviewed_at = datetime.now(timezone.utc)

    inv = db.query(Invoice).filter(Invoice.id == res.invoice_id).first()

    if payload.match_status:
        res.match_status = payload.match_status
    elif payload.decision == "approved" and res.match_status == "Requires Manual Review":
        res.match_status = "Matched"
        res.recommended_action = "Manually approved and reconciled."
    elif payload.decision == "rejected":
        if res.match_status == "Requires Manual Review":
            res.match_status = "Unmatched"
            res.payment_id = None
            res.payment_amount = 0
            res.difference_amount = res.invoice_amount
            res.match_confidence = None
            res.recommended_action = "Candidate match rejected; locate correct payment."

    if inv:
        if payload.decision == "approved" and res.match_status == "Matched":
            inv.status = "reconciled"
        elif res.match_status == "Duplicate":
            inv.status = "duplicate"

    log_history(
        db,
        event_type="manual_review",
        entity_type="reconciliation_result",
        entity_id=str(res.id),
        status="success",
        summary=f"Manual review ({payload.decision}) on invoice #{res.invoice_number} by {res.reviewed_by} -> {res.match_status}.",
        details={"notes": payload.review_notes, "final_status": res.match_status},
    )
    db.commit()
    db.refresh(res)
    return serialize_reconciliation_result(res)
