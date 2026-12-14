"""Security utilities for file validation, magic-byte inspection, and safe storage."""

import re
import uuid
from pathlib import Path
from typing import Iterable, Tuple

from fastapi import HTTPException, UploadFile, status

from app.core.config import get_settings


INVOICE_ALLOWED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg"}
PAYMENT_ALLOWED_EXTENSIONS = {".csv", ".xlsx", ".xls"}

MAGIC_SIGNATURES = {
    ".pdf": (b"%PDF",),
    ".png": (b"\x89PNG\r\n\x1a\n",),
    ".jpg": (b"\xff\xd8\xff",),
    ".jpeg": (b"\xff\xd8\xff",),
    ".xlsx": (b"PK\x03\x04", b"PK\x05\x06"),
    ".xls": (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1", b"PK\x03\x04"),
}


def sanitize_filename(filename: str) -> str:
    """Strip directory traversal components and unsafe characters from filenames."""
    base = Path(filename or "upload").name
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", base)
    return cleaned[:120] or "upload"


def validate_magic_bytes(ext: str, content: bytes) -> bool:
    """Verify file header matches expected magic bytes (or valid text for CSV)."""
    if ext == ".csv":
        if not content:
            return False
        # Reject binary headers disguised as CSV
        if content.startswith((b"%PDF", b"\x89PNG", b"\xff\xd8\xff", b"PK\x03\x04", b"\x7fELF", b"MZ")):
            return False
        try:
            content[:4096].decode("utf-8")
            return True
        except UnicodeDecodeError:
            try:
                content[:4096].decode("latin-1")
                return b"\x00" not in content[:4096]
            except UnicodeDecodeError:
                return False

    signatures = MAGIC_SIGNATURES.get(ext)
    if not signatures:
        return False
    return any(content.startswith(sig) for sig in signatures)


async def read_and_validate_upload(
    upload_file: UploadFile,
    allowed_extensions: Iterable[str],
) -> Tuple[str, str, bytes]:
    """Read an uploaded file, enforce extension, size limit, and magic bytes."""
    settings = get_settings()
    if not upload_file or not upload_file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No file was provided in the upload request.",
        )

    safe_name = sanitize_filename(upload_file.filename)
    ext = Path(safe_name).suffix.lower()
    allowed = {e.lower() for e in allowed_extensions}
    if ext not in allowed:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"Unsupported file type '{ext}'. Allowed types: {', '.join(sorted(allowed))}.",
        )

    content = await upload_file.read()
    if len(content) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )
    if len(content) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds maximum allowed size of {settings.MAX_UPLOAD_SIZE_MB} MB.",
        )
    if not validate_magic_bytes(ext, content):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File content does not match the declared '{ext}' file format.",
        )

    return safe_name, ext, content


def save_safe_file(directory: Path, safe_filename: str, content: bytes) -> Path:
    """Persist validated bytes under a unique UUID-prefixed name inside directory."""
    resolved_dir = directory.resolve()
    resolved_dir.mkdir(parents=True, exist_ok=True)
    stored_name = f"{uuid.uuid4().hex}_{safe_filename}"
    target = (resolved_dir / stored_name).resolve()
    if not target.is_relative_to(resolved_dir):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid target storage path.",
        )
    target.write_bytes(content)
    return target
