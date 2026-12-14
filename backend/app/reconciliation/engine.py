"""AI-assisted and rule-based invoice-to-payment reconciliation engine."""

import json
import re
import uuid
from datetime import date
from decimal import Decimal
from typing import Dict, List, Optional, Set, Tuple

from rapidfuzz import fuzz
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.models import Invoice, Payment, ReconciliationResult
from app.schemas.schemas import ReconciliationRulesConfig


LEGAL_SUFFIXES = (
    "incorporated",
    "inc",
    "llc",
    "ltd",
    "limited",
    "corp",
    "corporation",
    "co",
    "company",
    "plc",
    "gmbh",
    "pvt",
    "private",
)

NON_SETTLED_STATUSES = {"failed", "cancelled", "canceled", "reversed", "void", "declined"}


def normalize_identifier(value: Optional[str]) -> str:
    """Normalize invoice numbers and transaction references for resilient comparison."""
    if not value:
        return ""
    return re.sub(r"[^A-Z0-9]", "", value.upper().strip())


def normalize_vendor_name(name: Optional[str]) -> str:
    """Normalize company/vendor names by removing punctuation and common legal suffixes."""
    if not name:
        return ""
    cleaned = re.sub(r"[^a-z0-9\s]", " ", name.lower()).strip()
    tokens = [t for t in cleaned.split() if t and t not in LEGAL_SUFFIXES]
    return " ".join(tokens) if tokens else cleaned


def compute_vendor_similarity(vendor_a: str, vendor_b: str) -> float:
    """Compute fuzzy vendor similarity (0-100) using RapidFuzz token_sort_ratio + partial boost."""
    norm_a = normalize_vendor_name(vendor_a)
    norm_b = normalize_vendor_name(vendor_b)
    if not norm_a or not norm_b:
        return 0.0
    if norm_a == norm_b:
        return 100.0
    sort_score = float(fuzz.token_sort_ratio(norm_a, norm_b))
    set_score = float(fuzz.token_set_ratio(norm_a, norm_b))
    # Weighted blend favoring token_sort_ratio while rewarding subset matches like "Acme" vs "Acme Cloud"
    blended = 0.65 * sort_score + 0.35 * set_score
    return round(min(100.0, blended), 2)


def _date_diff_days(inv_date: Optional[date], pay_date: Optional[date]) -> Optional[int]:
    if not inv_date or not pay_date:
        return None
    return (pay_date - inv_date).days


def _detect_duplicate_invoices(invoices: List[Invoice]) -> Dict[int, Invoice]:
    """Return mapping of duplicate invoice ID -> primary (canonical) Invoice."""
    duplicates: Dict[int, Invoice] = {}
    seen_by_number: Dict[str, Invoice] = {}
    seen_by_signature: Dict[Tuple[str, str, Optional[date]], Invoice] = {}

    ordered = sorted(invoices, key=lambda inv: (inv.created_at, inv.id))
    for inv in ordered:
        norm_num = normalize_identifier(inv.invoice_number)
        if norm_num and norm_num not in {"UNKNOWNINV", "UNKNOWN"}:
            if norm_num in seen_by_number:
                duplicates[inv.id] = seen_by_number[norm_num]
                continue
            seen_by_number[norm_num] = inv

        sig = (
            normalize_vendor_name(inv.vendor_name),
            f"{Decimal(inv.total_amount):.2f}",
            inv.invoice_date,
        )
        if sig[0] and sig[2] is not None:
            if sig in seen_by_signature:
                duplicates[inv.id] = seen_by_signature[sig]
                continue
            seen_by_signature[sig] = inv

    return duplicates


def _build_default_rules() -> ReconciliationRulesConfig:
    settings = get_settings()
    return ReconciliationRulesConfig(
        vendor_fuzzy_threshold=settings.RECON_VENDOR_FUZZY_THRESHOLD,
        amount_tolerance=settings.RECON_AMOUNT_TOLERANCE,
        partial_payment_min_ratio=settings.RECON_PARTIAL_PAYMENT_MIN_RATIO,
        date_window_days=settings.RECON_DATE_WINDOW_DAYS,
    )


def run_reconciliation_engine(
    db: Session,
    rules: Optional[ReconciliationRulesConfig] = None,
) -> Tuple[str, List[ReconciliationResult]]:
    """
    Execute multi-stage reconciliation across all invoices and payments.

    Stages:
    1. Duplicate invoice detection.
    2. Direct invoice number / payment reference matching (single and multi-payment aggregation).
    3. Fuzzy vendor + amount + date heuristic matching for unreferenced payments.
    4. Classification with transparent reasoning and manual-review gating.
    """
    cfg = rules or _build_default_rules()
    run_id = uuid.uuid4().hex[:12]

    invoices: List[Invoice] = db.query(Invoice).order_by(Invoice.id.asc()).all()
    payments: List[Payment] = db.query(Payment).order_by(Payment.id.asc()).all()

    # Clear previous reconciliation rows to maintain one authoritative record per invoice
    db.query(ReconciliationResult).delete()
    db.flush()

    duplicate_map = _detect_duplicate_invoices(invoices)

    # Index payments by normalized invoice_reference
    payments_by_ref: Dict[str, List[Payment]] = {}
    for p in payments:
        ref = normalize_identifier(p.invoice_reference)
        if ref:
            payments_by_ref.setdefault(ref, []).append(p)

    used_payment_ids: Set[int] = set()
    results: List[ReconciliationResult] = []
    tolerance = Decimal(str(cfg.amount_tolerance))

    # Pass 1: Duplicates & Exact Invoice Reference Matches
    deferred_invoices: List[Invoice] = []

    for inv in invoices:
        inv_amt = Decimal(inv.total_amount).quantize(Decimal("0.01"))

        if inv.id in duplicate_map:
            primary = duplicate_map[inv.id]
            inv.status = "duplicate"
            res = ReconciliationResult(
                run_id=run_id,
                invoice_id=inv.id,
                payment_id=None,
                matched_payment_ids=json.dumps([]),
                invoice_number=inv.invoice_number,
                vendor_name=inv.vendor_name,
                invoice_amount=inv_amt,
                payment_amount=Decimal("0.00"),
                difference_amount=inv_amt,
                match_status="Duplicate",
                match_confidence=98.0,
                vendor_similarity=compute_vendor_similarity(inv.vendor_name, primary.vendor_name),
                reason=(
                    f"Duplicate of invoice #{primary.invoice_number} (ID {primary.id}, "
                    f"vendor '{primary.vendor_name}', amount {primary.total_amount} {primary.currency})."
                ),
                explanation_details=json.dumps([
                    f"Duplicate check triggered against primary invoice ID {primary.id}.",
                    f"Normalized invoice number '{normalize_identifier(inv.invoice_number)}' or vendor/amount/date signature matched.",
                    "Excluded from payment allocation to prevent double-counting.",
                ]),
                recommended_action="Verify duplicate submission and delete or archive the redundant invoice.",
                review_status="pending_review",
            )
            results.append(res)
            continue

        norm_inv_num = normalize_identifier(inv.invoice_number)
        ref_candidates = [
            p for p in payments_by_ref.get(norm_inv_num, [])
            if p.id not in used_payment_ids
        ]

        if not ref_candidates:
            deferred_invoices.append(inv)
            continue

        active_candidates = [
            p for p in ref_candidates if (p.payment_status or "").lower() not in NON_SETTLED_STATUSES
        ]
        if not active_candidates:
            first_p = ref_candidates[0]
            res = ReconciliationResult(
                run_id=run_id,
                invoice_id=inv.id,
                payment_id=first_p.id,
                matched_payment_ids=json.dumps([p.id for p in ref_candidates]),
                invoice_number=inv.invoice_number,
                vendor_name=inv.vendor_name,
                invoice_amount=inv_amt,
                payment_amount=Decimal("0.00"),
                difference_amount=inv_amt,
                match_status="Requires Manual Review",
                match_confidence=55.0,
                vendor_similarity=compute_vendor_similarity(inv.vendor_name, first_p.vendor_name),
                reason=(
                    f"Payment(s) reference invoice {inv.invoice_number}, but payment status is "
                    f"'{first_p.payment_status}'."
                ),
                explanation_details=json.dumps([
                    f"Invoice reference matched transaction {first_p.transaction_id}.",
                    f"Payment status '{first_p.payment_status}' is not settled/completed.",
                ]),
                recommended_action="Confirm settlement status with bank/payment gateway before approving.",
                review_status="pending_review",
            )
            results.append(res)
            continue

        for p in active_candidates:
            used_payment_ids.add(p.id)

        primary_payment = active_candidates[0]
        total_paid = sum((Decimal(p.transaction_amount) for p in active_candidates), Decimal("0.00")).quantize(
            Decimal("0.01")
        )
        diff = (inv_amt - total_paid).quantize(Decimal("0.01"))
        vendor_sims = [compute_vendor_similarity(inv.vendor_name, p.vendor_name) for p in active_candidates]
        avg_vendor_sim = round(sum(vendor_sims) / len(vendor_sims), 2)

        explanations: List[str] = [
            f"Exact invoice reference match on '{inv.invoice_number}' ({len(active_candidates)} transaction(s): "
            + ", ".join(p.transaction_id for p in active_candidates)
            + ").",
            f"Vendor similarity score: {avg_vendor_sim:.1f}% (threshold: {cfg.vendor_fuzzy_threshold:.1f}%).",
            f"Invoice amount: {inv_amt:.2f} {inv.currency} vs. Paid amount: {total_paid:.2f} (diff: {diff:.2f}).",
        ]

        # Currency mismatch check
        currency_mismatch = any(
            (p.currency or "USD").upper() != (inv.currency or "USD").upper() for p in active_candidates
        )
        if currency_mismatch:
            explanations.append("Currency mismatch detected between invoice and payment transaction.")

        # Date comparison check
        date_warning = False
        for p in active_candidates:
            dd = _date_diff_days(inv.invoice_date, p.payment_date)
            if dd is not None:
                explanations.append(f"Transaction {p.transaction_id} paid {dd} day(s) relative to invoice date.")
                if dd < -7 or abs(dd) > cfg.date_window_days:
                    date_warning = True

        # Classification rules
        if avg_vendor_sim < cfg.vendor_fuzzy_threshold:
            match_status = "Vendor Mismatch"
            confidence = round(max(25.0, 45.0 + avg_vendor_sim * 0.4), 2)
            reason = (
                f"Invoice reference '{inv.invoice_number}' matched transaction {primary_payment.transaction_id}, "
                f"but vendor '{inv.vendor_name}' differs from payment beneficiary '{primary_payment.vendor_name}' "
                f"({avg_vendor_sim:.1f}% similarity < {cfg.vendor_fuzzy_threshold:.1f}% threshold)."
            )
            action = "Verify beneficiary/vendor identity and confirm whether payment belongs to this invoice."
            review_status = "pending_review"
            inv.status = "verified" if inv.is_verified else "pending_review"
        elif abs(diff) <= tolerance and not currency_mismatch:
            if date_warning or len(active_candidates) > 1:
                confidence = round(min(96.0, 75.0 + avg_vendor_sim * 0.2), 2)
            else:
                confidence = round(min(99.9, 65.0 + avg_vendor_sim * 0.35), 2)

            if date_warning:
                match_status = "Requires Manual Review"
                reason = (
                    f"Invoice #{inv.invoice_number} matches reference, vendor ({avg_vendor_sim:.1f}%), and amount, "
                    f"but payment date falls outside the {cfg.date_window_days}-day window."
                )
                action = "Verify payment date discrepancy and approve match."
                review_status = "pending_review"
            else:
                match_status = "Matched"
                if len(active_candidates) > 1:
                    reason = (
                        f"Matched across {len(active_candidates)} installment payments totaling {total_paid:.2f} "
                        f"with {avg_vendor_sim:.1f}% vendor similarity."
                    )
                else:
                    reason = (
                        f"Exact invoice reference '{inv.invoice_number}' matched transaction "
                        f"{primary_payment.transaction_id}, amount within tolerance, and vendor similarity {avg_vendor_sim:.1f}%."
                    )
                action = "No action required — reconciled."
                review_status = "auto"
                inv.status = "reconciled"
        elif (
            Decimal("0.00") < total_paid < (inv_amt - tolerance)
            and inv_amt > 0
            and cfg.partial_payment_min_ratio <= (float(total_paid) / float(inv_amt)) <= 0.90
        ):
            match_status = "Partially Matched"
            pct_paid = (float(total_paid) / float(inv_amt)) * 100.0 if inv_amt > 0 else 0.0
            confidence = round(min(92.0, 55.0 + avg_vendor_sim * 0.3), 2)
            reason = (
                f"Partial payment detected: {total_paid:.2f} of {inv_amt:.2f} paid ({pct_paid:.1f}%), "
                f"remaining balance {diff:.2f}."
            )
            action = "Track remaining balance or await final installment payment."
            review_status = "pending_review"
        else:
            match_status = "Amount Mismatch"
            confidence = round(min(88.0, 50.0 + avg_vendor_sim * 0.3), 2)
            if currency_mismatch:
                reason = (
                    f"Invoice #{inv.invoice_number} currency ({inv.currency}) differs from payment currency "
                    f"({primary_payment.currency})."
                )
                action = "Confirm FX conversion rate and approve adjusted settlement."
            else:
                direction = "underpaid" if diff > 0 else "overpaid"
                reason = (
                    f"Amount mismatch: invoice {inv_amt:.2f} vs. payment {total_paid:.2f} "
                    f"({direction} by {abs(diff):.2f})."
                )
                action = "Investigate discrepancy (bank fees, tax withholding, or overpayment) and resolve."
            review_status = "pending_review"

        results.append(
            ReconciliationResult(
                run_id=run_id,
                invoice_id=inv.id,
                payment_id=primary_payment.id,
                matched_payment_ids=json.dumps([p.id for p in active_candidates]),
                invoice_number=inv.invoice_number,
                vendor_name=inv.vendor_name,
                invoice_amount=inv_amt,
                payment_amount=total_paid,
                difference_amount=diff,
                match_status=match_status,
                match_confidence=confidence,
                vendor_similarity=avg_vendor_sim,
                reason=reason,
                explanation_details=json.dumps(explanations),
                recommended_action=action,
                review_status=review_status,
            )
        )

    # Pass 2: Heuristic / Fuzzy matching for invoices without an exact invoice_reference hit
    unallocated_payments = [
        p
        for p in payments
        if p.id not in used_payment_ids and (p.payment_status or "").lower() not in NON_SETTLED_STATUSES
    ]

    for inv in deferred_invoices:
        inv_amt = Decimal(inv.total_amount).quantize(Decimal("0.01"))
        best_candidate: Optional[Payment] = None
        best_score = -1.0
        best_vendor_sim = 0.0

        for p in unallocated_payments:
            if p.id in used_payment_ids:
                continue
            v_sim = compute_vendor_similarity(inv.vendor_name, p.vendor_name)
            if v_sim < cfg.vendor_fuzzy_threshold:
                continue

            dd = _date_diff_days(inv.invoice_date, p.payment_date)
            if dd is not None and (dd < -14 or dd > cfg.date_window_days):
                continue

            p_amt = Decimal(p.transaction_amount).quantize(Decimal("0.01"))
            amt_ratio = 1.0 - min(1.0, abs(float(inv_amt - p_amt)) / max(float(inv_amt), 1.0))
            score = 0.55 * v_sim + 45.0 * amt_ratio
            if score > best_score:
                best_score = score
                best_candidate = p
                best_vendor_sim = v_sim

        if best_candidate is None:
            results.append(
                ReconciliationResult(
                    run_id=run_id,
                    invoice_id=inv.id,
                    payment_id=None,
                    matched_payment_ids=json.dumps([]),
                    invoice_number=inv.invoice_number,
                    vendor_name=inv.vendor_name,
                    invoice_amount=inv_amt,
                    payment_amount=Decimal("0.00"),
                    difference_amount=inv_amt,
                    match_status="Unmatched",
                    match_confidence=None,
                    vendor_similarity=None,
                    reason="No matching payment transaction found by invoice reference, vendor similarity, or amount.",
                    explanation_details=json.dumps([
                        f"Searched {len(payments)} payment records; no transaction referenced '{inv.invoice_number}'.",
                        f"No unallocated payment met the {cfg.vendor_fuzzy_threshold:.1f}% vendor similarity and {cfg.date_window_days}-day date criteria.",
                    ]),
                    recommended_action="Follow up with AP/AR or upload updated payment records.",
                    review_status="pending_review",
                )
            )
            continue

        used_payment_ids.add(best_candidate.id)
        p_amt = Decimal(best_candidate.transaction_amount).quantize(Decimal("0.01"))
        diff = (inv_amt - p_amt).quantize(Decimal("0.01"))
        dd = _date_diff_days(inv.invoice_date, best_candidate.payment_date)
        explanations = [
            f"No exact invoice_reference match found for '{inv.invoice_number}' (payment ref: '{best_candidate.invoice_reference or 'N/A'}').",
            f"Candidate transaction {best_candidate.transaction_id} matched by vendor similarity ({best_vendor_sim:.1f}%).",
            f"Invoice amount {inv_amt:.2f} vs. candidate payment {p_amt:.2f} (diff: {diff:.2f}).",
        ]
        if dd is not None:
            explanations.append(f"Payment date delta: {dd} day(s) after invoice date.")

        # Never auto-confirm unreferenced fuzzy matches!
        if abs(diff) <= tolerance:
            confidence = round(min(87.0, 45.0 + best_vendor_sim * 0.4), 2)
            match_status = "Requires Manual Review"
            reason = (
                f"Possible match with {best_candidate.transaction_id}: vendor '{best_candidate.vendor_name}' "
                f"({best_vendor_sim:.1f}% similarity) and exact amount {p_amt:.2f}, but invoice reference "
                f"('{best_candidate.invoice_reference or 'missing'}') does not match '{inv.invoice_number}'."
            )
            action = "Review invoice reference and manually approve or reject this candidate match."
        elif Decimal("0.00") < p_amt < (inv_amt - tolerance):
            confidence = round(min(74.0, 35.0 + best_vendor_sim * 0.35), 2)
            match_status = "Requires Manual Review"
            reason = (
                f"Uncertain partial candidate {best_candidate.transaction_id} for vendor '{best_candidate.vendor_name}' "
                f"({best_vendor_sim:.1f}% similarity); payment {p_amt:.2f} is less than invoice {inv_amt:.2f} "
                f"and invoice reference is missing/mismatched."
            )
            action = "Confirm whether this payment is an unreferenced partial settlement."
        else:
            confidence = round(min(69.0, 30.0 + best_vendor_sim * 0.35), 2)
            match_status = "Amount Mismatch"
            reason = (
                f"Candidate transaction {best_candidate.transaction_id} matched vendor '{best_candidate.vendor_name}' "
                f"({best_vendor_sim:.1f}% similarity) without matching invoice reference, and amounts differ by {abs(diff):.2f}."
            )
            action = "Verify whether this transaction corresponds to this invoice and resolve discrepancy."

        results.append(
            ReconciliationResult(
                run_id=run_id,
                invoice_id=inv.id,
                payment_id=best_candidate.id,
                matched_payment_ids=json.dumps([best_candidate.id]),
                invoice_number=inv.invoice_number,
                vendor_name=inv.vendor_name,
                invoice_amount=inv_amt,
                payment_amount=p_amt,
                difference_amount=diff,
                match_status=match_status,
                match_confidence=confidence,
                vendor_similarity=best_vendor_sim,
                reason=reason,
                explanation_details=json.dumps(explanations),
                recommended_action=action,
                review_status="pending_review",
            )
        )

    for res in results:
        db.add(res)
    db.flush()
    return run_id, results
