"""OCR and structured invoice field extraction service using pypdf, pypdfium2, OpenCV, WinOCR, and optional Tesseract/RapidOCR."""

import asyncio
import concurrent.futures
import os
import re
import shutil
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np
import pypdf
import pypdfium2 as pdfium
from PIL import Image

from app.core.config import get_settings


try:
    import winocr
except ImportError:  # pragma: no cover
    winocr = None

try:
    import pytesseract
except ImportError:  # pragma: no cover
    pytesseract = None

try:
    from rapidocr_onnxruntime import RapidOCR
except Exception:  # pragma: no cover
    RapidOCR = None


_rapidocr_instance = None
_rapidocr_checked = False


def _get_rapidocr():
    global _rapidocr_instance, _rapidocr_checked
    if not _rapidocr_checked:
        _rapidocr_checked = True
        if RapidOCR is not None:
            try:
                _rapidocr_instance = RapidOCR()
            except Exception:
                _rapidocr_instance = None
    return _rapidocr_instance


@dataclass
class OCRResult:
    raw_text: str
    confidence: float
    engine: str
    extracted_fields: Dict[str, Any]
    warnings: List[str] = field(default_factory=list)


def preprocess_image_for_ocr(image_bgr: np.ndarray) -> np.ndarray:
    """Apply upscaling, grayscale conversion, denoising, and contrast enhancement."""
    if image_bgr is None or image_bgr.size == 0:
        raise ValueError("Empty or unreadable image buffer.")

    height, width = image_bgr.shape[:2]
    if width < 1400:
        scale = 1400.0 / max(width, 1)
        image_bgr = cv2.resize(
            image_bgr,
            (int(width * scale), int(height * scale)),
            interpolation=cv2.INTER_CUBIC,
        )

    gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY) if len(image_bgr.shape) == 3 else image_bgr
    denoised = cv2.fastNlMeansDenoising(gray, h=7)
    clahe = cv2.createCLAHE(clipLimit=1.8, tileGridSize=(8, 8))
    enhanced = clahe.apply(denoised)
    return cv2.cvtColor(enhanced, cv2.COLOR_GRAY2BGR)


def _tesseract_available() -> Optional[str]:
    settings = get_settings()
    if settings.TESSERACT_CMD and Path(settings.TESSERACT_CMD).exists():
        return settings.TESSERACT_CMD
    found = shutil.which("tesseract")
    if found:
        return found
    for candidate in (
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
    ):
        if os.path.exists(candidate):
            return candidate
    return None


def _run_winocr(image_bgr: np.ndarray) -> Tuple[str, float]:
    """Execute Windows native OCR safely whether or not an asyncio loop is active."""
    if winocr is None:
        return "", 0.0

    def _invoke() -> Dict[str, Any]:
        return winocr.recognize_cv2_sync(image_bgr, lang="en")

    try:
        asyncio.get_running_loop()
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            result = pool.submit(_invoke).result(timeout=30)
    except RuntimeError:
        result = _invoke()

    lines = [ln.get("text", "").strip() for ln in result.get("lines", []) if ln.get("text", "").strip()]
    text = "\n".join(lines).strip() or str(result.get("text", "")).strip()
    if not text:
        return "", 0.0
    # WinRT OCR does not emit per-word probabilities; estimate heuristic confidence by word density
    word_count = sum(len(ln.get("words", [])) for ln in result.get("lines", []))
    confidence = round(min(94.0, 78.0 + min(word_count, 30) * 0.5), 2)
    return text, confidence


def _run_ocr_on_image_array(image_bgr: np.ndarray) -> Tuple[str, float, str]:
    """Run OCR on a BGR numpy image using configured engine with automatic fallback."""
    settings = get_settings()
    processed = preprocess_image_for_ocr(image_bgr)
    engine_pref = settings.OCR_ENGINE.lower().strip()
    tess_cmd = _tesseract_available()

    if engine_pref == "tesseract" and pytesseract is not None and tess_cmd:
        pytesseract.pytesseract.tesseract_cmd = tess_cmd
        pil_img = Image.fromarray(cv2.cvtColor(processed, cv2.COLOR_BGR2RGB))
        text = pytesseract.image_to_string(pil_img)
        data = pytesseract.image_to_data(pil_img, output_type=pytesseract.Output.DICT)
        confs = [float(c) for c in data.get("conf", []) if str(c).lstrip("-").isdigit() and float(c) >= 0]
        avg_conf = round(sum(confs) / len(confs), 2) if confs else 75.0
        return text.strip(), avg_conf, "tesseract"

    if engine_pref in {"auto", "winocr"} and winocr is not None:
        txt, conf = _run_winocr(processed)
        if not txt:
            txt, conf = _run_winocr(image_bgr)
        if txt:
            return txt, conf, "winocr"

    rapid = _get_rapidocr()
    if rapid is not None:
        res, _ = rapid(processed)
        if not res:
            res, _ = rapid(image_bgr)
        if res:
            lines: List[str] = []
            scores: List[float] = []
            sorted_res = sorted(res, key=lambda item: (round(item[0][0][1] / 12), item[0][0][0]))
            current_y = None
            line_tokens: List[str] = []
            for box, txt_val, score in sorted_res:
                y = box[0][1]
                if current_y is None or abs(y - current_y) <= 14:
                    line_tokens.append(str(txt_val).strip())
                    if current_y is None:
                        current_y = y
                else:
                    lines.append("  ".join(line_tokens))
                    line_tokens = [str(txt_val).strip()]
                    current_y = y
                scores.append(float(score) * 100.0)
            if line_tokens:
                lines.append("  ".join(line_tokens))
            avg_conf = round(sum(scores) / len(scores), 2) if scores else 0.0
            return "\n".join(lines).strip(), avg_conf, "rapidocr"

    if pytesseract is not None and tess_cmd:
        pytesseract.pytesseract.tesseract_cmd = tess_cmd
        pil_img = Image.fromarray(cv2.cvtColor(processed, cv2.COLOR_BGR2RGB))
        text = pytesseract.image_to_string(pil_img)
        return text.strip(), 70.0, "tesseract"

    return "", 0.0, "none"


def extract_text_from_file(file_path: Path) -> Tuple[str, float, str]:
    """Extract text from PDF (digital or scanned) or image (PNG/JPG)."""
    ext = file_path.suffix.lower()

    if ext == ".pdf":
        reader = pypdf.PdfReader(str(file_path))
        digital_pages: List[str] = [(page.extract_text() or "") for page in reader.pages]
        combined_digital = "\n".join(digital_pages).strip()
        if len(combined_digital) >= 35:
            return combined_digital, 96.0, "pypdf-text"

        pdf_doc = pdfium.PdfDocument(str(file_path))
        ocr_texts: List[str] = []
        confs: List[float] = []
        used_engine = "winocr"
        try:
            for page_idx in range(len(pdf_doc)):
                page = pdf_doc[page_idx]
                bitmap = page.render(scale=2.5)
                pil_image = bitmap.to_pil().convert("RGB")
                img = cv2.cvtColor(np.array(pil_image), cv2.COLOR_RGB2BGR)
                txt, conf, eng = _run_ocr_on_image_array(img)
                if txt:
                    ocr_texts.append(txt)
                    confs.append(conf)
                    used_engine = f"pypdfium+{eng}"
        finally:
            pdf_doc.close()
        avg_conf = round(sum(confs) / len(confs), 2) if confs else 0.0
        return "\n".join(ocr_texts).strip(), avg_conf, used_engine

    data = np.fromfile(str(file_path), dtype=np.uint8)
    image_bgr = cv2.imdecode(data, cv2.IMREAD_COLOR)
    if image_bgr is None:
        raise ValueError(f"Unable to decode image file: {file_path.name}")
    return _run_ocr_on_image_array(image_bgr)


def _parse_date_string(raw: str) -> Optional[date]:
    if not raw:
        return None
    cleaned = re.sub(r"\s+", " ", raw.strip().rstrip(".,;"))
    formats = (
        "%Y-%m-%d",
        "%Y/%m/%d",
        "%m/%d/%Y",
        "%d/%m/%Y",
        "%m-%d-%Y",
        "%d-%m-%Y",
        "%b %d, %Y",
        "%B %d, %Y",
        "%d %b %Y",
        "%d %B %Y",
        "%d-%b-%Y",
        "%d-%B-%Y",
    )
    for fmt in formats:
        try:
            return datetime.strptime(cleaned, fmt).date()
        except ValueError:
            continue
    return None


def _parse_decimal_string(raw: str) -> Optional[Decimal]:
    if not raw:
        return None
    cleaned = re.sub(r"[^\d.,-]", "", raw.strip())
    if not cleaned:
        return None
    if "," in cleaned and "." in cleaned:
        if cleaned.rfind(",") > cleaned.rfind("."):
            cleaned = cleaned.replace(".", "").replace(",", ".")
        else:
            cleaned = cleaned.replace(",", "")
    elif "," in cleaned:
        parts = cleaned.split(",")
        if len(parts[-1]) == 2:
            cleaned = cleaned.replace(",", ".")
        else:
            cleaned = cleaned.replace(",", "")
    try:
        return Decimal(cleaned).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError):
        return None


def _detect_currency(text: str) -> str:
    code_match = re.search(r"\b(USD|EUR|GBP|INR|CAD|AUD|JPY|SGD|CHF)\b", text, re.IGNORECASE)
    if code_match:
        return code_match.group(1).upper()
    if "€" in text:
        return "EUR"
    if "£" in text:
        return "GBP"
    if "₹" in text or "Rs." in text:
        return "INR"
    if "¥" in text:
        return "JPY"
    return "USD"


def _normalize_ocr_monetary_text(text: str) -> str:
    """Repair common OCR spacing and O/0 substitutions in monetary expressions."""
    # Collapse spaces around thousands commas, e.g. "1 ,650.00" -> "1,650.00"
    fixed = re.sub(r"(\d)\s*,\s*(\d{3})", r"\1,\2", text)
    # Repair O/o misread as 0 in decimal cents, e.g. ".OO" -> ".00", ".O5" -> ".05"
    fixed = re.sub(
        r"(\d[.,])([Oo0])([Oo0\d])\b",
        lambda m: f"{m.group(1)}{'0' if m.group(2) in 'Oo' else m.group(2)}{'0' if m.group(3) in 'Oo' else m.group(3)}",
        fixed,
    )
    return fixed


def extract_invoice_fields(raw_text: str) -> Tuple[Dict[str, Any], List[str]]:
    """Parse structured invoice attributes from OCR or PDF text."""
    warnings: List[str] = []
    text = _normalize_ocr_monetary_text(raw_text or "")
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]

    # 1. Invoice Number
    invoice_number = ""
    inv_patterns = [
        r"(?:Invoice\s*(?:Number|No\.?|#|ID)|Inv\.?\s*(?:No\.?|#))\s*[:#\-]?\s*([A-Z0-9][A-Z0-9\-/]{2,32})",
        r"\b(INV[-/]\d{3,}[A-Z0-9\-]*)\b",
        r"(?:Bill\s*(?:Number|No\.?|#))\s*[:#\-]?\s*([A-Z0-9][A-Z0-9\-/]{2,32})",
    ]
    for pat in inv_patterns:
        match = re.search(pat, text, re.IGNORECASE)
        if match:
            candidate = match.group(1).strip().rstrip(".,;:")
            if candidate.lower() not in {"number", "date", "amount", "total", "invoice"}:
                invoice_number = candidate
                break

    if not invoice_number:
        invoice_number = "UNKNOWN-INV"
        warnings.append("Invoice number could not be confidently extracted; please verify.")

    # 2. Vendor Name
    vendor_name = ""
    vendor_patterns = [
        r"(?:Vendor|Supplier|Billed\s*By|Issuer|From|Company)\s*[:\-]\s*([A-Za-z0-9&.,'()\- ]{2,80})",
    ]
    for pat in vendor_patterns:
        match = re.search(pat, text, re.IGNORECASE)
        if match:
            cand = match.group(1).strip()
            cand = re.split(
                r"\s{2,}|\t|(?:\b(?:Invoice|Date|Bill\s*To|Tax)\b)",
                cand,
                maxsplit=1,
                flags=re.IGNORECASE,
            )[0].strip()
            if len(cand) >= 2:
                vendor_name = cand
                break

    if not vendor_name:
        skip_keywords = {"invoice", "tax invoice", "bill to", "ship to", "page", "receipt", "statement", "remit to"}
        for ln in lines[:6]:
            low = ln.lower()
            if any(k in low for k in skip_keywords):
                continue
            if re.search(r"^\d+([/-]\d+)*$", ln):
                continue
            cleaned = re.split(r"\s{2,}", ln)[0].strip()
            if len(cleaned) >= 3 and any(c.isalpha() for c in cleaned):
                vendor_name = cleaned[:100]
                break

    if not vendor_name:
        vendor_name = "Unknown Vendor"
        warnings.append("Vendor name could not be extracted; please enter manually.")

    # 3. Invoice Date & Due Date
    date_token = r"(\d{4}[-/]\d{1,2}[-/]\d{1,2}|\d{1,2}[-/]\d{1,2}[-/]\d{2,4}|[A-Za-z]{3,9}\s+\d{1,2},?\s+\d{4}|\d{1,2}[-\s][A-Za-z]{3,9}[-\s]\d{4})"
    invoice_date: Optional[date] = None
    due_date: Optional[date] = None

    inv_date_match = re.search(
        rf"(?:Invoice\s*Date|Issue\s*Date|Date\s*of\s*Issue|Issued(?:\s*On)?)\s*[:\-]?\s*{date_token}",
        text,
        re.IGNORECASE,
    )
    if inv_date_match:
        invoice_date = _parse_date_string(inv_date_match.group(1))

    due_date_match = re.search(
        rf"(?:Due\s*Date|Payment\s*Due|Pay\s*By)\s*[:\-]?\s*{date_token}",
        text,
        re.IGNORECASE,
    )
    if due_date_match:
        due_date = _parse_date_string(due_date_match.group(1))

    if invoice_date is None:
        generic_date = re.search(rf"\bDate\s*[:\-]?\s*{date_token}", text, re.IGNORECASE)
        if generic_date:
            invoice_date = _parse_date_string(generic_date.group(1))

    if invoice_date is None:
        warnings.append("Invoice date was not detected.")

    # 4. Currency
    currency = _detect_currency(text)

    # 5. Tax Amount
    tax_amount = Decimal("0.00")
    tax_match = re.search(
        r"(?:Sales\s*Tax|Tax\s*Amount|VAT|GST|Tax)\s*(?:\([^)]*\))?\s*[:\-]?\s*(?:USD|EUR|GBP|INR|CAD|AUD|[€£₹$¥])?\s*([\d,]+\.\d{2}|\d[\d,]*)",
        text,
        re.IGNORECASE,
    )
    if tax_match:
        parsed_tax = _parse_decimal_string(tax_match.group(1))
        if parsed_tax is not None:
            tax_amount = parsed_tax

    # 6. Total Amount
    total_amount: Optional[Decimal] = None
    total_patterns = [
        r"(?:Grand\s*Total|Total\s*Amount\s*Due|Total\s*Amount|Amount\s*Due|Balance\s*Due|Invoice\s*Total)\s*[:\-]?\s*(?:USD|EUR|GBP|INR|CAD|AUD|[€£₹$¥])?\s*([\d,]+\.\d{2}|\d[\d,]*)",
        r"(?<!Sub)(?<!Sub-)\bTotal\b\s*[:\-]?\s*(?:USD|EUR|GBP|INR|CAD|AUD|[€£₹$¥])?\s*([\d,]+\.\d{2})",
    ]
    for pat in total_patterns:
        matches = re.findall(pat, text, re.IGNORECASE)
        if matches:
            parsed = _parse_decimal_string(matches[-1])
            if parsed is not None and parsed > 0:
                total_amount = parsed
                break

    if total_amount is None:
        currency_nums = re.findall(r"[€£₹$¥]\s*([\d,]+\.\d{2})", text)
        parsed_nums = [_parse_decimal_string(n) for n in currency_nums]
        valid_nums = [n for n in parsed_nums if n is not None]
        if valid_nums:
            total_amount = max(valid_nums)
            warnings.append("Total amount inferred from largest monetary figure; please confirm.")
        else:
            total_amount = Decimal("0.00")
            warnings.append("Total amount could not be extracted; please enter manually.")

    if due_date and invoice_date and due_date < invoice_date:
        warnings.append("Extracted due date is earlier than invoice date; please verify.")
    if tax_amount > total_amount and total_amount > 0:
        warnings.append("Extracted tax amount exceeds total amount; please verify.")

    fields = {
        "invoice_number": invoice_number,
        "vendor_name": vendor_name,
        "invoice_date": invoice_date.isoformat() if invoice_date else None,
        "due_date": due_date.isoformat() if due_date else None,
        "total_amount": float(total_amount),
        "tax_amount": float(tax_amount),
        "currency": currency,
    }
    return fields, warnings


def process_invoice_document(file_path: Path) -> OCRResult:
    """Full pipeline: read file, run OCR/text extraction, and parse structured fields."""
    raw_text, confidence, engine = extract_text_from_file(file_path)
    fields, warnings = extract_invoice_fields(raw_text)
    if not raw_text.strip():
        warnings.insert(0, "No text could be extracted from the uploaded file.")
    return OCRResult(
        raw_text=raw_text,
        confidence=confidence,
        engine=engine,
        extracted_fields=fields,
        warnings=warnings,
    )
