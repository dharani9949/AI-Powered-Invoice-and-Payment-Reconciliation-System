"""Payment record upload (CSV/Excel), retrieval, and management API routes."""

from typing import List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import PAYMENT_ALLOWED_EXTENSIONS, read_and_validate_upload, save_safe_file
from app.db.database import get_db
from app.models.models import Payment
from app.schemas.schemas import PaymentResponse, PaymentUploadResponse
from app.services.history_service import log_history
from app.services.payment_service import ingest_payment_file


router = APIRouter(prefix="/api/payments", tags=["Payments"])


@router.post("/upload", response_model=PaymentUploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_payments(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    """Upload payment transactions via CSV or Excel (.xlsx/.xls) and validate all rows."""
    settings = get_settings()
    safe_name, _ext, content = await read_and_validate_upload(file, PAYMENT_ALLOWED_EXTENSIONS)
    stored_path = save_safe_file(settings.payment_upload_dir, safe_name, content)

    try:
        batch_id, total_rows, imported, skipped, errors = ingest_payment_file(db, stored_path, safe_name)
    except ValueError as exc:
        stored_path.unlink(missing_ok=True)
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    except Exception as exc:
        stored_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unable to parse payment file: {exc}",
        ) from exc

    log_history(
        db,
        event_type="payment_upload",
        entity_type="payment_batch",
        entity_id=batch_id,
        filename=safe_name,
        status="warning" if errors else "success",
        summary=f"Uploaded '{safe_name}': {len(imported)} imported, {skipped} duplicates skipped, {len(errors)} validation issues.",
        details={"total_rows": total_rows, "imported": len(imported), "skipped": skipped, "error_count": len(errors)},
    )
    db.commit()
    for p in imported:
        db.refresh(p)

    return PaymentUploadResponse(
        batch_id=batch_id,
        filename=safe_name,
        total_rows=total_rows,
        imported_count=len(imported),
        skipped_count=skipped,
        error_count=len(errors),
        errors=errors,
        payments=[PaymentResponse.model_validate(p) for p in imported],
    )


@router.get("", response_model=List[PaymentResponse])
def list_payments(
    search: Optional[str] = Query(default=None),
    payment_status: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    query = db.query(Payment)
    if search:
        like = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Payment.transaction_id.ilike(like),
                Payment.vendor_name.ilike(like),
                Payment.invoice_reference.ilike(like),
            )
        )
    if payment_status and payment_status != "all":
        query = query.filter(Payment.payment_status == payment_status.lower())
    payments = query.order_by(Payment.payment_date.desc(), Payment.id.desc()).all()
    return [PaymentResponse.model_validate(p) for p in payments]


@router.delete("/{payment_id}")
def delete_payment(payment_id: int, db: Session = Depends(get_db)):
    payment = db.query(Payment).filter(Payment.id == payment_id).first()
    if not payment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Payment record not found.")

    tx_id = payment.transaction_id
    db.delete(payment)
    log_history(
        db,
        event_type="payment_delete",
        entity_type="payment",
        entity_id=str(payment_id),
        status="success",
        summary=f"Deleted payment transaction {tx_id}.",
    )
    db.commit()
    return {"message": f"Payment {tx_id} deleted.", "id": payment_id}
