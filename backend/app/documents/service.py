"""Safe text extraction for PDF / DOCX / TXT / MD / CSV, plus simple keyword retrieval.
(Vector search / OCR / advanced RAG are listed as pending in the README.)"""
import csv
import io
import re
import zipfile
from fastapi import HTTPException

ALLOWED = {"pdf", "docx", "txt", "md", "csv"}
MAX_CHARS = 400_000  # per document stored


def extract_text(filename: str, data: bytes) -> tuple[str, str]:
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in ALLOWED:
        raise HTTPException(400, "Unsupported file type. Allowed: PDF, DOCX, TXT, MD, CSV.")
    # Check the real content, not just the name.
    if ext == "pdf" and not data.startswith(b"%PDF"):
        raise HTTPException(400, "This file is not a real PDF.")
    if ext == "docx" and not (data[:2] == b"PK" and zipfile.is_zipfile(io.BytesIO(data))):
        raise HTTPException(400, "This file is not a real DOCX.")
    try:
        if ext == "pdf":
            from pypdf import PdfReader
            reader = PdfReader(io.BytesIO(data))
            if reader.is_encrypted:
                raise HTTPException(400, "Password-protected PDFs are not supported.")
            text = "\n\n".join((p.extract_text() or "") for p in reader.pages)
            if not text.strip():
                raise HTTPException(400, "No text found. This looks like a scanned PDF (OCR is not implemented yet).")
        elif ext == "docx":
            import docx
            d = docx.Document(io.BytesIO(data))
            parts = [p.text for p in d.paragraphs]
            for t in d.tables:
                for row in t.rows:
                    parts.append(" | ".join(c.text for c in row.cells))
            text = "\n".join(parts)
        elif ext == "csv":
            raw = data.decode("utf-8-sig", errors="replace")
            rows = list(csv.reader(io.StringIO(raw)))
            text = "\n".join(" | ".join(r) for r in rows)
        else:
            text = data.decode("utf-8", errors="replace")
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(400, "Could not read this file. It may be damaged.")
    text = text.replace("\x00", "").strip()
    if not text:
        raise HTTPException(400, "The file has no readable text.")
    return ext, text[:MAX_CHARS]


def _chunks(text: str, size: int = 1500, overlap: int = 200) -> list[str]:
    out, i = [], 0
    while i < len(text):
        out.append(text[i:i + size])
        i += size - overlap
    return out


def _words(s: str) -> list[str]:
    return [w for w in re.findall(r"\w+", s.lower()) if len(w) > 2]


def build_context(docs: list, question: str, budget: int = 12000) -> str:
    """Whole documents if they fit; otherwise the most relevant chunks for the question."""
    if not docs:
        return ""
    if sum(len(d.text) for d in docs) <= budget:
        return "\n\n".join(f"### {d.filename}\n{d.text}" for d in docs)
    q = set(_words(question))
    scored = []
    for d in docs:
        for idx, c in enumerate(_chunks(d.text)):
            words = _words(c)
            score = sum(1 for w in words if w in q) / (len(words) ** 0.5 + 1)
            scored.append((score if q else -idx, d.filename, idx, c))
    scored.sort(key=lambda t: t[0], reverse=True)
    picked, used = [], 0
    for score, name, idx, c in scored:
        if used + len(c) > budget:
            break
        picked.append((name, idx, c))
        used += len(c)
    picked.sort(key=lambda t: (t[0], t[1]))
    return "\n\n".join(f"### {n} (excerpt)\n{c}" for n, _, c in picked)
