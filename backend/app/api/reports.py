"""Downloadable reconciliation reports (CSV, Excel, PDF) and JSON previews."""

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session, joinedload

from app.db.database import get_db
from app.models.models import ReconciliationResult
from app.reports.generator import filter_results_for_report, generate_report_bytes
from app.services.history_service import log_history
from app.services.serializers import serialize_reconciliation_result


router = APIRouter(prefix="/api/reports", tags=["Reports"])


@router.get("/preview")
def preview_report(
    report_type: str = Query(default="summary"),
    db: Session = Depends(get_db),
):
    if report_type not in {"summary", "matched", "unmatched", "mismatch"}:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid report_type.")
    rows = filter_results_for_report(db, report_type)
    # Eager load payment metadata if needed
    ids = [r.id for r in rows]
    enriched = (
        db.query(ReconciliationResult)
        .options(joinedload(ReconciliationResult.payment))
        .filter(ReconciliationResult.id.in_(ids))
        .order_by(ReconciliationResult.id.asc())
        .all()
        if ids
        else []
    )
    return {
        "report_type": report_type,
        "count": len(enriched),
        "total_invoice_amount": round(sum(float(r.invoice_amount) for r in enriched), 2),
        "total_payment_amount": round(sum(float(r.payment_amount) for r in enriched), 2),
        "rows": [serialize_reconciliation_result(r) for r in enriched],
    }


@router.get("/download")
def download_report(
    report_type: str = Query(default="summary"),
    format: str = Query(default="csv"),
    db: Session = Depends(get_db),
):
    try:
        content, media_type, filename = generate_report_bytes(db, report_type, format)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    log_history(
        db,
        event_type="report_export",
        entity_type="report",
        filename=filename,
        status="success",
        summary=f"Exported '{report_type}' report in {format.upper()} format.",
    )
    db.commit()

    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
