"""Resume parser.

Pipeline:
1. extract raw text from PDF/DOCX
2. LLM extracts structured JSON (Resume)
3. LLM derives ResumeInference (seniority, yoe, gaps, ...)

We split the work into two LLM calls because the second one benefits from
the structured output of the first, and we want the user's raw text +
parsed JSON to be persisted even if inference fails.
"""

from __future__ import annotations

import io
from typing import Any

from app.core.logging import get_logger
from app.domain.resume import Resume, ResumeInference
from app.infrastructure.llm.base import LLMProvider

log = get_logger("services.parser")

RESUME_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "personal": {
            "type": "object",
            "properties": {
                "full_name": {"type": "string"},
                "email": {"type": "string"},
                "phone": {"type": ["string", "null"]},
                "location": {"type": ["string", "null"]},
                "links": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["full_name", "email"],
        },
        "summary": {"type": "string"},
        "experience": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "company": {"type": "string"},
                    "title": {"type": "string"},
                    "start": {"type": ["string", "null"]},
                    "end": {"type": ["string", "null"]},
                    "location": {"type": ["string", "null"]},
                    "bullets": {"type": "array", "items": {"type": "string"}},
                    "stack": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["company", "title"],
            },
        },
        "skills": {"type": "array", "items": {"type": "string"}},
        "technical": {"type": "array", "items": {"type": "string"}},
        "projects": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "description": {"type": "string"},
                    "link": {"type": ["string", "null"]},
                    "stack": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["name", "description"],
            },
        },
        "education": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "institution": {"type": "string"},
                    "degree": {"type": ["string", "null"]},
                    "field": {"type": ["string", "null"]},
                    "start": {"type": ["string", "null"]},
                    "end": {"type": ["string", "null"]},
                    "gpa": {"type": ["number", "null"]},
                },
                "required": ["institution"],
            },
        },
        "certifications": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "issuer": {"type": ["string", "null"]},
                    "issued": {"type": ["string", "null"]},
                    "expires": {"type": ["string", "null"]},
                },
                "required": ["name"],
            },
        },
        "languages": {"type": "array", "items": {"type": "string"}},
        "awards": {"type": "array", "items": {"type": "string"}},
        "publications": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["personal", "summary", "experience", "skills", "technical", "projects", "education"],
}

INFERENCE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "primary_role": {"type": "string"},
        "secondary_roles": {"type": "array", "items": {"type": "string"}},
        "seniority": {
            "type": "string",
            "enum": ["intern", "junior", "mid", "senior", "staff", "principal", "manager", "director", "executive"],
        },
        "years_of_experience": {"type": "number"},
        "preferred_industries": {"type": "array", "items": {"type": "string"}},
        "domain_expertise": {"type": "array", "items": {"type": "string"}},
        "core_technologies": {"type": "array", "items": {"type": "string"}},
        "ats_readiness": {"type": "number", "minimum": 0, "maximum": 1},
        "strengths": {"type": "array", "items": {"type": "string"}},
        "weaknesses": {"type": "array", "items": {"type": "string"}},
        "skill_gaps": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["primary_role", "seniority", "years_of_experience", "ats_readiness"],
}


class ResumeParser:
    def __init__(self, llm: LLMProvider) -> None:
        self.llm = llm

    # ---- text extraction ----
    @staticmethod
    def extract_text(data: bytes, filename: str) -> str:
        name = filename.lower()
        if name.endswith(".pdf"):
            return _extract_pdf(data)
        if name.endswith(".docx"):
            return _extract_docx(data)
        if name.endswith(".txt") or name.endswith(".md"):
            return data.decode("utf-8", errors="replace")
        # Best-effort: try PDF, then DOCX, then UTF-8 text.
        try:
            return _extract_pdf(data)
        except Exception:
            pass
        try:
            return _extract_docx(data)
        except Exception:
            pass
        return data.decode("utf-8", errors="replace")

    # ---- structured extraction ----
    async def parse(self, text: str) -> Resume:
        prompt = (
            "Extract a structured representation of the following resume as JSON. "
            "Be conservative: omit fields you can't find rather than guessing. "
            "For 'summary', write a 2-3 sentence professional summary. "
            "Normalize skill names (e.g. 'React.js' -> 'React', 'Postgres' -> 'PostgreSQL').\n\n"
            f"RESUME:\n```\n{text[:12000]}\n```"
        )
        raw = await self.llm.structured(prompt, RESUME_SCHEMA)
        # date coercion: schema returns ISO strings
        for exp in raw.get("experience", []):
            for k in ("start", "end"):
                if exp.get(k) and isinstance(exp[k], str):
                    exp[k] = _parse_iso_date(exp[k])
        for edu in raw.get("education", []):
            for k in ("start", "end"):
                if edu.get(k) and isinstance(edu[k], str):
                    edu[k] = _parse_iso_date(edu[k])
        for cert in raw.get("certifications", []):
            for k in ("issued", "expires"):
                if cert.get(k) and isinstance(cert[k], str):
                    cert[k] = _parse_iso_date(cert[k])
        return Resume.model_validate(raw)

    async def infer(self, text: str, resume: Resume) -> ResumeInference:
        prompt = (
            "Given the following resume text and its structured form, infer the candidate's "
            "primary/secondary roles, seniority, years of experience, core technologies, ATS "
            "readiness (0-1), strengths, weaknesses, and skill gaps. Return JSON.\n\n"
            f"RESUME TEXT:\n```\n{text[:6000]}\n```\n\n"
            f"STRUCTURED:\n{resume.model_dump_json(indent=2)[:6000]}"
        )
        raw = await self.llm.structured(prompt, INFERENCE_SCHEMA)
        return ResumeInference.model_validate(raw)


# ---- helpers ----
def _extract_pdf(data: bytes) -> str:
    """Try pdfplumber (more layout-aware), fall back to PyPDF2."""
    try:
        import pdfplumber

        with pdfplumber.open(io.BytesIO(data)) as pdf:
            chunks: list[str] = []
            for page in pdf.pages:
                txt = page.extract_text() or ""
                if txt:
                    chunks.append(txt)
            if chunks:
                return "\n\n".join(chunks)
    except Exception:  # noqa: BLE001
        pass
    try:
        from PyPDF2 import PdfReader

        reader = PdfReader(io.BytesIO(data))
        return "\n\n".join((p.extract_text() or "") for p in reader.pages)
    except Exception as exc:  # noqa: BLE001
        log.warning("pdf extract failed", error=str(exc))
        return ""


def _extract_docx(data: bytes) -> str:
    from docx import Document  # python-docx

    doc = Document(io.BytesIO(data))
    parts: list[str] = []
    for p in doc.paragraphs:
        if p.text:
            parts.append(p.text)
    for table in doc.tables:
        for row in table.rows:
            row_text = " | ".join(c.text for c in row.cells if c.text)
            if row_text:
                parts.append(row_text)
    return "\n".join(parts)


def _parse_iso_date(s: str):
    from datetime import date

    s = s.strip()
    for fmt in ("%Y-%m-%d", "%Y-%m", "%Y/%m", "%Y"):
        try:
            return date.strptime(s, fmt)
        except ValueError:
            continue
    return None
