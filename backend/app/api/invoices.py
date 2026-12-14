"""Invoice upload, OCR extraction, retrieval, update, and deletion API routes."""

import json
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import INVOICE_ALLOWED_EXTENSIONS, read_and_validate_upload, save_safe_file
from app.db.database import get_db
from app.models.models import Invoice
from app.ocr.extractor import process_invoice_document
from app.schemas.schemas import InvoiceOCRPreview, InvoiceResponse, InvoiceUpdate
from app.services.history_service import log_history
from app.services.serializers import serialize_invoice


router = APIRouter(prefix="/api/invoices", tags=["Invoices"])


def _parse_iso_date(val: Optional[str]) -> Optional[date]:
    if not val:
        return None
    try:
        return date.fromisoformat(val)
    except ValueError:
        return None


@router.post("/upload", response_model=InvoiceOCRPreview, status_code=status.HTTP_201_CREATED)
async def upload_invoice(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    """Upload a PDF, JPG, or PNG invoice, run OCR extraction, and persist draft record."""
    settings = get_settings()
    safe_name, ext, content = await read_and_validate_upload(file, INVOICE_ALLOWED_EXTENSIONS)
    stored_path = save_safe_file(settings.invoice_upload_dir, safe_name, content)

    try:
        ocr_result = await run_in_threadpool(process_invoice_document, stored_path)
    except Exception as exc:
        stored_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Failed to process invoice document with OCR: {exc}",
        ) from exc

    fields = ocr_result.extracted_fields
    inv = Invoice(
        invoice_number=str(fields.get("invoice_number") or "UNKNOWN-INV")[:100],
        vendor_name=str(fields.get("vendor_name") or "Unknown Vendor")[:255],
        invoice_date=_parse_iso_date(fields.get("invoice_date")),
        due_date=_parse_iso_date(fields.get("due_date")),
        total_amount=Decimal(str(fields.get("total_amount") or 0)).quantize(Decimal("0.01")),
        tax_amount=Decimal(str(fields.get("tax_amount") or 0)).quantize(Decimal("0.01")),
        currency=str(fields.get("currency") or "USD")[:10],
        original_filename=safe_name,
        stored_file_path=str(stored_path),
        file_type=ext.lstrip("."),
        ocr_raw_text=ocr_result.raw_text,
        ocr_confidence=ocr_result.confidence,
        ocr_engine=ocr_result.engine,
        extraction_warnings=json.dumps(ocr_result.warnings),
        is_verified=False,
        status="pending_review",
    )
    db.add(inv)
    db.flush()

    log_history(
        db,
        event_type="invoice_upload",
        entity_type="invoice",
        entity_id=str(inv.id),
        filename=safe_name,
        status="warning" if ocr_result.warnings else "success",
        summary=f"Uploaded '{safe_name}' -> extracted #{inv.invoice_number} ({inv.vendor_name}, {inv.total_amount} {inv.currency})",
        details={"ocr_engine": ocr_result.engine, "ocr_confidence": ocr_result.confidence, "warnings": ocr_result.warnings},
    )
    db.commit()
    db.refresh(inv)

    return InvoiceOCRPreview(
        invoice=serialize_invoice(inv),
        extracted_fields=fields,
        validation_errors=ocr_result.warnings,
    )


@router.get("", response_model=List[InvoiceResponse])
def list_invoices(
    search: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
):
    query = db.query(Invoice)
    if search:
        like = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Invoice.invoice_number.ilike(like),
                Invoice.vendor_name.ilike(like),
                Invoice.original_filename.ilike(like),
            )
        )
    if status_filter and status_filter != "all":
        query = query.filter(Invoice.status == status_filter)
    invoices = query.order_by(Invoice.created_at.desc(), Invoice.id.desc()).all()
    return [serialize_invoice(inv) for inv in invoices]


@router.get("/{invoice_id}", response_model=InvoiceResponse)
def get_invoice(invoice_id: int, db: Session = Depends(get_db)):
    inv = db.query(Invoice).filter(Invoice.id == invoice_id).first()
    if not inv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found.")
    return serialize_invoice(inv)


@router.get("/{invoice_id}/file")
def get_invoice_file(invoice_id: int, db: Session = Depends(get_db)):
    settings = get_settings()
    inv = db.query(Invoice).filter(Invoice.id == invoice_id).first()
    if not inv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found.")

    path = Path(inv.stored_file_path).resolve()
    if not path.is_relative_to(settings.invoice_upload_dir.resolve()) or not path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Stored invoice file not found.")

    media_map = {
        "pdf": "application/pdf",
        "png": "image/png",
        "jpg": "image/jpeg",
        "jpeg": "image/jpeg",
    }
    return FileResponse(path, media_type=media_map.get(inv.file_type, "application/octet-stream"), filename=inv.original_filename)


@router.put("/{invoice_id}", response_model=InvoiceResponse)
def update_invoice(invoice_id: int, payload: InvoiceUpdate, db: Session = Depends(get_db)):
    inv = db.query(Invoice).filter(Invoice.id == invoice_id).first()
    if not inv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found.")

    update_data = payload.model_dump(exclude_unset=True)
    if "invoice_date" in update_data and "due_date" in update_data:
        inv_dt = update_data["invoice_date"]
        due_dt = update_data["due_date"]
        if inv_dt and due_dt and due_dt < inv_dt:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Due date cannot be earlier than invoice date.",
            )

    for key, value in update_data.items():
        setattr(inv, key, value)

    # Clear warnings once user explicitly verifies/saves corrected data
    if update_data.get("is_verified", True):
        inv.is_verified = True
        if inv.status == "pending_review":
            inv.status = "verified"
        inv.extraction_warnings = json.dumps([])

    log_history(
        db,
        event_type="invoice_update",
        entity_type="invoice",
        entity_id=str(inv.id),
        filename=inv.original_filename,
        status="success",
        summary=f"Verified/updated invoice #{inv.invoice_number} ({inv.vendor_name}, {inv.total_amount} {inv.currency})",
    )
    db.commit()
    db.refresh(inv)
    return serialize_invoice(inv)


@router.delete("/{invoice_id}")
def delete_invoice(invoice_id: int, db: Session = Depends(get_db)):
    settings = get_settings()
    inv = db.query(Invoice).filter(Invoice.id == invoice_id).first()
    if not inv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found.")

    inv_num = inv.invoice_number
    fname = inv.original_filename
    stored_path = Path(inv.stored_file_path).resolve()

    db.delete(inv)
    log_history(
        db,
        event_type="invoice_delete",
        entity_type="invoice",
        entity_id=str(invoice_id),
        filename=fname,
        status="success",
        summary=f"Deleted invoice #{inv_num} ({fname}).",
    )
    db.commit()

    if stored_path.is_relative_to(settings.invoice_upload_dir.resolve()) and stored_path.exists():
        stored_path.unlink(missing_ok=True)

    return {"message": f"Invoice #{inv_num} deleted successfully.", "id": invoice_id}
