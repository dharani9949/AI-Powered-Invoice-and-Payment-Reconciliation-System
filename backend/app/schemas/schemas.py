"""Pydantic request and response schemas with strict field validation."""

from datetime import date, datetime
from decimal import Decimal
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


VALID_CURRENCIES = {"USD", "EUR", "GBP", "INR", "CAD", "AUD", "JPY", "SGD", "CHF"}

MATCH_STATUS_VALUES = (
    "Matched",
    "Partially Matched",
    "Unmatched",
    "Amount Mismatch",
    "Vendor Mismatch",
    "Duplicate",
    "Requires Manual Review",
)


class InvoiceBase(BaseModel):
    invoice_number: str = Field(..., min_length=1, max_length=100)
    vendor_name: str = Field(..., min_length=1, max_length=255)
    invoice_date: Optional[date] = None
    due_date: Optional[date] = None
    total_amount: Decimal = Field(..., ge=0)
    tax_amount: Optional[Decimal] = Field(default=Decimal("0.00"), ge=0)
    currency: str = Field(default="USD", min_length=3, max_length=10)

    @field_validator("invoice_number", "vendor_name")
    @classmethod
    def strip_required_strings(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be blank.")
        return cleaned

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, value: str) -> str:
        code = value.strip().upper()
        if len(code) < 3:
            raise ValueError("Currency code must be at least 3 characters.")
        return code


class InvoiceUpdate(BaseModel):
    invoice_number: Optional[str] = Field(default=None, min_length=1, max_length=100)
    vendor_name: Optional[str] = Field(default=None, min_length=1, max_length=255)
    invoice_date: Optional[date] = None
    due_date: Optional[date] = None
    total_amount: Optional[Decimal] = Field(default=None, ge=0)
    tax_amount: Optional[Decimal] = Field(default=None, ge=0)
    currency: Optional[str] = Field(default=None, min_length=3, max_length=10)
    is_verified: Optional[bool] = None
    status: Optional[str] = None

    @field_validator("invoice_number", "vendor_name")
    @classmethod
    def strip_optional_strings(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be blank.")
        return cleaned

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        return value.strip().upper()


class InvoiceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    invoice_number: str
    vendor_name: str
    invoice_date: Optional[date] = None
    due_date: Optional[date] = None
    total_amount: float
    tax_amount: Optional[float] = 0.0
    currency: str
    original_filename: str
    file_type: str
    ocr_raw_text: Optional[str] = None
    ocr_confidence: Optional[float] = None
    ocr_engine: Optional[str] = None
    extraction_warnings: List[str] = Field(default_factory=list)
    is_verified: bool
    status: str
    created_at: datetime
    updated_at: datetime


class InvoiceOCRPreview(BaseModel):
    invoice: InvoiceResponse
    extracted_fields: Dict[str, Any]
    validation_errors: List[str] = Field(default_factory=list)


class PaymentCreate(BaseModel):
    transaction_id: str = Field(..., min_length=1, max_length=120)
    payment_date: Optional[date] = None
    vendor_name: str = Field(..., min_length=1, max_length=255)
    invoice_reference: Optional[str] = Field(default=None, max_length=120)
    transaction_amount: Decimal = Field(..., gt=0)
    currency: str = Field(default="USD", min_length=3, max_length=10)
    payment_status: str = Field(default="completed", max_length=50)


class PaymentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    transaction_id: str
    payment_date: Optional[date] = None
    vendor_name: str
    invoice_reference: Optional[str] = None
    transaction_amount: float
    currency: str
    payment_status: str
    source_filename: Optional[str] = None
    batch_id: Optional[str] = None
    created_at: datetime


class PaymentRowError(BaseModel):
    row_number: int
    transaction_id: Optional[str] = None
    error: str


class PaymentUploadResponse(BaseModel):
    batch_id: str
    filename: str
    total_rows: int
    imported_count: int
    skipped_count: int
    error_count: int
    errors: List[PaymentRowError] = Field(default_factory=list)
    payments: List[PaymentResponse] = Field(default_factory=list)


class ReconciliationRulesConfig(BaseModel):
    vendor_fuzzy_threshold: float = Field(default=80.0, ge=40.0, le=100.0)
    amount_tolerance: float = Field(default=0.01, ge=0.0, le=10000.0)
    partial_payment_min_ratio: float = Field(default=0.05, ge=0.01, le=0.99)
    date_window_days: int = Field(default=60, ge=1, le=365)


class ReconciliationRunRequest(BaseModel):
    rules: Optional[ReconciliationRulesConfig] = None


class ReconciliationResultResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    run_id: str
    invoice_id: int
    payment_id: Optional[int] = None
    matched_payment_ids: List[int] = Field(default_factory=list)
    invoice_number: str
    vendor_name: str
    invoice_amount: float
    payment_amount: float
    difference_amount: float
    match_status: str
    match_confidence: Optional[float] = None
    vendor_similarity: Optional[float] = None
    reason: str
    explanation_details: List[str] = Field(default_factory=list)
    recommended_action: str
    review_status: str
    reviewed_by: Optional[str] = None
    review_notes: Optional[str] = None
    reviewed_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    # Enriched payment info if linked
    payment_transaction_id: Optional[str] = None
    payment_vendor_name: Optional[str] = None
    payment_date: Optional[date] = None


class ReconciliationReviewRequest(BaseModel):
    decision: Literal["approved", "rejected"]
    match_status: Optional[
        Literal[
            "Matched",
            "Partially Matched",
            "Unmatched",
            "Amount Mismatch",
            "Vendor Mismatch",
            "Duplicate",
            "Requires Manual Review",
        ]
    ] = None
    reviewed_by: str = Field(default="Finance Reviewer", min_length=1, max_length=120)
    review_notes: Optional[str] = Field(default=None, max_length=1000)


class ReconciliationRunSummary(BaseModel):
    run_id: str
    total_invoices_processed: int
    status_breakdown: Dict[str, int]
    total_invoice_amount: float
    total_reconciled_amount: float
    results: List[ReconciliationResultResponse]


class ProcessingHistoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    event_type: str
    entity_type: Optional[str] = None
    entity_id: Optional[str] = None
    filename: Optional[str] = None
    status: str
    summary: str
    details: Optional[Dict[str, Any]] = None
    created_at: datetime


class DashboardStatsResponse(BaseModel):
    total_invoices: int
    total_payments: int
    matched_invoices: int
    partially_matched_invoices: int
    unmatched_invoices: int
    mismatched_payments: int
    duplicate_invoices: int
    requires_review_count: int
    total_invoice_amount: float
    total_payment_amount: float
    total_reconciled_amount: float
    reconciliation_rate: float
    status_distribution: List[Dict[str, Any]]
    vendor_comparison: List[Dict[str, Any]]
    recent_activity: List[ProcessingHistoryResponse]
