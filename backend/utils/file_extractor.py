"""
file_extractor.py
--------------------
Job: take an uploaded file (a Werkzeug FileStorage object, from
request.files) and return its plain text content, regardless of whether it
was uploaded as a PDF, DOCX, or plain TXT file.

Design decisions:
- Returns a consistent {"success": bool, "text": str, "message": str} shape
  no matter which file type was uploaded or what went wrong -- the calling
  route (create_job() in jobs_routes.py) only ever needs to check
  extraction["success"] and either use extraction["text"] or return
  extraction["message"] as the error, without needing to know or care which
  branch ran internally.
- File type is detected from the filename's extension, not from the
  browser-supplied MIME type. Browsers are notoriously inconsistent about
  what Content-Type they attach to a given file, but the extension the user
  chose is far more reliable for this kind of routing decision.
- Errors (corrupt file, unsupported extension, empty extracted text) are all
  caught and turned into a clean success=False result -- never an uncaught
  exception bubbling up into the route and turning into a raw 500 with a
  stack trace the candidate/recruiter would see.
"""

import os
import io

from pypdf import PdfReader
from docx import Document

SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt"}


def extract_text_from_file(file) -> dict:
    """
    Extracts plain text from an uploaded file.

    Args:
        file: a Werkzeug FileStorage object, e.g. request.files["file"].

    Returns:
        {"success": True, "text": "...", "message": ""} on success, or
        {"success": False, "text": "", "message": "human-readable reason"}
        on any failure (unsupported type, corrupt file, empty content).
    """
    if file is None or file.filename == "":
        return {"success": False, "text": "", "message": "No file was uploaded"}

    _, extension = os.path.splitext(file.filename.lower())

    if extension not in SUPPORTED_EXTENSIONS:
        return {
            "success": False,
            "text": "",
            "message": f"Unsupported file type '{extension}'. "
                       f"Supported types: {', '.join(sorted(SUPPORTED_EXTENSIONS))}",
        }

    try:
        if extension == ".pdf":
            text = _extract_from_pdf(file)
        elif extension == ".docx":
            text = _extract_from_docx(file)
        else:  # .txt
            text = _extract_from_txt(file)
    except Exception as e:
        return {
            "success": False,
            "text": "",
            "message": f"Failed to read '{file.filename}': {e}",
        }

    text = text.strip()
    if not text:
        return {
            "success": False,
            "text": "",
            "message": f"No readable text found in '{file.filename}'. "
                       "The file may be empty, corrupt, or a scanned image with no text layer.",
        }

    return {"success": True, "text": text, "message": ""}


def _extract_from_pdf(file) -> str:
    reader = PdfReader(file)
    pages_text = [page.extract_text() or "" for page in reader.pages]
    return "\n".join(pages_text)


def _extract_from_docx(file) -> str:
    # python-docx needs a file-like object it can seek on; FileStorage
    # supports .read(), so wrap it in BytesIO to be safe across versions.
    document = Document(io.BytesIO(file.read()))
    paragraphs_text = [p.text for p in document.paragraphs]
    return "\n".join(paragraphs_text)


def _extract_from_txt(file) -> str:
    raw_bytes = file.read()
    return raw_bytes.decode("utf-8", errors="replace")