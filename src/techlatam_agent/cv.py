"""Reads the user's CV on this computer. Read-only: the file is never written or moved."""

from pathlib import Path

import docx
from pypdf import PdfReader
from pypdf.errors import PdfReadError

SUPPORTED = (".pdf", ".docx", ".md", ".markdown", ".txt")


class CVError(Exception):
    """The CV can't be read. The message says why and what to do."""


def read(path: Path, max_mb: float) -> str:
    if not path.is_file():
        raise CVError(f"No CV file at {path}.")
    suffix = path.suffix.lower()
    if suffix not in SUPPORTED:
        raise CVError(f"{path.name}: unsupported file type. Use PDF, DOCX, Markdown or plain text.")
    if path.stat().st_size > max_mb * 1024 * 1024:
        raise CVError(f"{path.name} is larger than {max_mb:g} MB (cv.max_mb).")
    try:
        text = _pdf(path) if suffix == ".pdf" else _docx(path) if suffix == ".docx" else path.read_text("utf-8")
    except (PdfReadError, ValueError, KeyError, OSError) as err:
        raise CVError(f"Can't read {path.name}: {type(err).__name__}.") from None
    text = "\n".join(line.rstrip() for line in text.splitlines()).strip()
    if not text:
        raise CVError(f"No text found in {path.name} (a scanned PDF?). Try a DOCX, Markdown or text version.")
    return text


def _pdf(path: Path) -> str:
    reader = PdfReader(path)
    if reader.is_encrypted:
        raise CVError(f"{path.name} is password-protected.")
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def _docx(path: Path) -> str:
    document = docx.Document(str(path))
    lines = [p.text for p in document.paragraphs]
    for table in document.tables:
        lines += [" | ".join(cell.text for cell in row.cells) for row in table.rows]
    return "\n".join(lines)
