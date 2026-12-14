"""Dashboard analytics and processing history API routes."""

from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.models.models import Invoice, Payment, ProcessingHistory, ReconciliationResult
from app.schemas.schemas import DashboardStatsResponse, ProcessingHistoryResponse
from app.services.serializers import serialize_history


router = APIRouter(prefix="/api", tags=["Dashboard & History"])


@router.get("/dashboard/stats", response_model=DashboardStatsResponse)
def get_dashboard_stats(db: Session = Depends(get_db)):
    invoices = db.query(Invoice).all()
    payments = db.query(Payment).all()
    results = db.query(ReconciliationResult).all()
    recent = (
        db.query(ProcessingHistory)
        .order_by(ProcessingHistory.created_at.desc(), ProcessingHistory.id.desc())
        .limit(10)
        .all()
    )

    total_invoices = len(invoices)
    total_payments = len(payments)
    total_invoice_amount = round(sum(float(inv.total_amount) for inv in invoices), 2)
    total_payment_amount = round(sum(float(p.transaction_amount) for p in payments), 2)

    status_counts: Dict[str, int] = {}
    for r in results:
        status_counts[r.match_status] = status_counts.get(r.match_status, 0) + 1

    matched_invoices = status_counts.get("Matched", 0)
    partially_matched = status_counts.get("Partially Matched", 0)
    unmatched_invoices = status_counts.get("Unmatched", 0)
    duplicate_invoices = status_counts.get("Duplicate", 0)
    requires_review = sum(1 for r in results if r.review_status == "pending_review")
    mismatched_payments = (
        status_counts.get("Amount Mismatch", 0)
        + status_counts.get("Vendor Mismatch", 0)
        + status_counts.get("Requires Manual Review", 0)
    )

    total_reconciled_amount = round(
        sum(
            float(r.payment_amount)
            for r in results
            if r.match_status in {"Matched", "Partially Matched"}
        ),
        2,
    )
    reconciliation_rate = (
        round((matched_invoices / total_invoices) * 100.0, 1) if total_invoices > 0 else 0.0
    )

    ordered_statuses = [
        "Matched",
        "Partially Matched",
        "Unmatched",
        "Amount Mismatch",
        "Vendor Mismatch",
        "Duplicate",
        "Requires Manual Review",
    ]
    status_distribution = [
        {"status": st, "count": status_counts.get(st, 0)}
        for st in ordered_statuses
        if status_counts.get(st, 0) > 0
    ]

    vendor_agg: Dict[str, Dict[str, float]] = {}
    for inv in invoices:
        key = inv.vendor_name
        entry = vendor_agg.setdefault(key, {"vendor": key, "invoiced": 0.0, "reconciled": 0.0})
        entry["invoiced"] = round(entry["invoiced"] + float(inv.total_amount), 2)
    for r in results:
        if r.match_status in {"Matched", "Partially Matched"}:
            entry = vendor_agg.setdefault(r.vendor_name, {"vendor": r.vendor_name, "invoiced": 0.0, "reconciled": 0.0})
            entry["reconciled"] = round(entry["reconciled"] + float(r.payment_amount), 2)

    vendor_comparison = sorted(vendor_agg.values(), key=lambda x: x["invoiced"], reverse=True)[:8]

    return DashboardStatsResponse(
        total_invoices=total_invoices,
        total_payments=total_payments,
        matched_invoices=matched_invoices,
        partially_matched_invoices=partially_matched,
        unmatched_invoices=unmatched_invoices,
        mismatched_payments=mismatched_payments,
        duplicate_invoices=duplicate_invoices,
        requires_review_count=requires_review,
        total_invoice_amount=total_invoice_amount,
        total_payment_amount=total_payment_amount,
        total_reconciled_amount=total_reconciled_amount,
        reconciliation_rate=reconciliation_rate,
        status_distribution=status_distribution,
        vendor_comparison=vendor_comparison,
        recent_activity=[serialize_history(h) for h in recent],
    )


@router.get("/history", response_model=List[ProcessingHistoryResponse])
def get_processing_history(
    event_type: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
):
    query = db.query(ProcessingHistory)
    if event_type and event_type != "all":
        query = query.filter(ProcessingHistory.event_type == event_type)
    items = (
        query.order_by(ProcessingHistory.created_at.desc(), ProcessingHistory.id.desc())
        .limit(limit)
        .all()
    )
    return [serialize_history(h) for h in items]
