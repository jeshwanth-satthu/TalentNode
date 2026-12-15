"""
file_extractor.py
--------------------
Extracts plain text from PDF, DOCX, and TXT uploads with size, extension,
magic-byte validation, and SHA-256 content hashing for duplicate detection.
"""

import hashlib
import io
import os

from docx import Document
from pypdf import PdfReader

SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt"}
MAX_UPLOAD_SIZE_BYTES = 10 * 1024 * 1024  # 10 MB


def compute_file_hash(raw_bytes: bytes) -> str:
    """Computes SHA-256 hex digest for duplicate resume detection."""
    return hashlib.sha256(raw_bytes).hexdigest()


def extract_text_from_file(file) -> dict:
    """
    Validates and extracts plain text from an uploaded file.

    Returns:
        {
            "success": bool,
            "text": str,
            "message": str,
            "file_hash": str,
            "file_size": int,
            "extension": str,
        }
    """
    if file is None or not getattr(file, "filename", ""):
        return {
            "success": False,
            "text": "",
            "message": "No file was uploaded",
            "file_hash": "",
            "file_size": 0,
            "extension": "",
        }

    _, extension = os.path.splitext(file.filename.lower())
    if extension not in SUPPORTED_EXTENSIONS:
        return {
            "success": False,
            "text": "",
            "message": (
                f"Unsupported file type '{extension}'. "
                f"Supported types: {', '.join(sorted(SUPPORTED_EXTENSIONS))}"
            ),
            "file_hash": "",
            "file_size": 0,
            "extension": extension,
        }

    raw_bytes = file.read()
    file_size = len(raw_bytes)
    if file_size == 0:
        return {
            "success": False,
            "text": "",
            "message": f"Uploaded file '{file.filename}' is empty.",
            "file_hash": "",
            "file_size": 0,
            "extension": extension,
        }

    if file_size > MAX_UPLOAD_SIZE_BYTES:
        return {
            "success": False,
            "text": "",
            "message": f"File '{file.filename}' exceeds maximum size of 10 MB.",
            "file_hash": "",
            "file_size": file_size,
            "extension": extension,
        }

    # Basic magic-byte validation to guard against renamed executables/invalid binaries
    if extension == ".pdf" and not raw_bytes.lstrip().startswith(b"%PDF"):
        return {
            "success": False,
            "text": "",
            "message": f"File '{file.filename}' does not appear to be a valid PDF.",
            "file_hash": "",
            "file_size": file_size,
            "extension": extension,
        }
    if extension == ".docx" and not raw_bytes.startswith(b"PK"):
        return {
            "success": False,
            "text": "",
            "message": f"File '{file.filename}' does not appear to be a valid DOCX archive.",
            "file_hash": "",
            "file_size": file_size,
            "extension": extension,
        }

    file_hash = compute_file_hash(raw_bytes)

    try:
        if extension == ".pdf":
            text = _extract_from_pdf(raw_bytes)
        elif extension == ".docx":
            text = _extract_from_docx(raw_bytes)
        else:
            text = _extract_from_txt(raw_bytes)
    except Exception as e:
        return {
            "success": False,
            "text": "",
            "message": f"Failed to read '{file.filename}': {e}",
            "file_hash": file_hash,
            "file_size": file_size,
            "extension": extension,
        }

    text = text.strip()
    if not text:
        return {
            "success": False,
            "text": "",
            "message": (
                f"No readable text found in '{file.filename}'. "
                "The file may be empty, corrupt, or a scanned image with no text layer."
            ),
            "file_hash": file_hash,
            "file_size": file_size,
            "extension": extension,
        }

    return {
        "success": True,
        "text": text,
        "message": "",
        "file_hash": file_hash,
        "file_size": file_size,
        "extension": extension,
    }


def _extract_from_pdf(raw_bytes: bytes) -> str:
    reader = PdfReader(io.BytesIO(raw_bytes))
    pages_text = [page.extract_text() or "" for page in reader.pages]
    return "\n".join(pages_text)


def _extract_from_docx(raw_bytes: bytes) -> str:
    document = Document(io.BytesIO(raw_bytes))
    parts = [p.text for p in document.paragraphs if p.text and p.text.strip()]
    for table in document.tables:
        for row in table.rows:
            row_cells = [cell.text.strip() for cell in row.cells if cell.text and cell.text.strip()]
            if row_cells:
                parts.append(" | ".join(row_cells))
    return "\n".join(parts)


def _extract_from_txt(raw_bytes: bytes) -> str:
    try:
        return raw_bytes.decode("utf-8")
    except UnicodeDecodeError:
        return raw_bytes.decode("latin-1", errors="replace")
