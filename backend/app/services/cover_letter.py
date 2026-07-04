"""Cover letter generation.

Multi-style (formal / conversational / technical / storytelling), persisted
as markdown, rendered to PDF and DOCX.
"""

from __future__ import annotations

import io
import uuid
from typing import Literal

import markdown as md
import weasyprint
from docx import Document

from app.core.logging import get_logger
from app.domain.repositories import CoverLetterRepository, JobRepository, ProfileRepository, ResumeRepository
from app.infrastructure.llm.base import LLMProvider
from app.infrastructure.storage.base import Storage

log = get_logger("services.cover_letter")

Style = Literal["formal", "conversational", "technical", "storytelling"]


class CoverLetterService:
    def __init__(
        self,
        profiles: ProfileRepository,
        jobs: JobRepository,
        resumes: ResumeRepository,
        letters: CoverLetterRepository,
        llm: LLMProvider,
        storage: Storage,
    ) -> None:
        self.profiles = profiles
        self.jobs = jobs
        self.resumes = resumes
        self.letters = letters
        self.llm = llm
        self.storage = storage

    async def generate(self, job_id: str, *, style: Style = "formal") -> dict:
        profile = await self.profiles.get()
        if not profile:
            raise RuntimeError("upload a resume first")
        job = await self.jobs.get(job_id)  # type: ignore[arg-type]
        if not job:
            raise KeyError(job_id)
        resume = profile.parsed_json or {}

        body = await self._write(resume, job, style)
        pdf_bytes, docx_bytes = _render(body)

        prof_id = profile.id
        suffix = uuid.uuid4().hex[:8]
        pdf_key = f"cover_letters/{prof_id}/{job.id}/{style}-{suffix}.pdf"
        docx_key = f"cover_letters/{prof_id}/{job.id}/{style}-{suffix}.docx"
        await self.storage.put_bytes(pdf_key, pdf_bytes, "application/pdf")
        await self.storage.put_bytes(docx_key, docx_bytes, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")

        letter = await self.letters.create(
            job_id=job.id, style=style, body_md=body, pdf_key=pdf_key, docx_key=docx_key
        )
        return {
            "id": str(letter.id),
            "style": style,
            "body_md": body,
            "pdf_url": self.storage.public_path(pdf_key),
            "docx_url": self.storage.public_path(docx_key),
        }

    async def _write(self, resume: dict, job, style: Style) -> str:
        style_guides = {
            "formal": "Professional, concise, 3 short paragraphs. Address hiring manager generically. End with a respectful sign-off.",
            "conversational": "Warm, first-person, like a letter from a colleague. 3 short paragraphs.",
            "technical": "Lead with 1-2 specific technical contributions that match the job. Show, don't tell.",
            "storytelling": "Open with a brief anecdote that connects to the role. 3 paragraphs.",
        }
        prompt = (
            f"Write a {style} cover letter for the role below. {style_guides[style]}\n"
            "Do not fabricate experience; base every claim on the candidate's resume.\n\n"
            f"CANDIDATE:\nName: {resume.get('personal',{}).get('full_name','')}\n"
            f"Summary: {resume.get('summary','')}\n"
            f"Top skills: {', '.join((resume.get('skills') or [])[:10])}\n"
            f"Top stack: {', '.join((resume.get('technical') or [])[:10])}\n\n"
            f"JOB: {job.title} @ {job.company}\n"
            f"Location: {job.location or 'unknown'} ({job.remote_type})\n"
            f"DESCRIPTION (first 3000 chars):\n{job.description[:3000]}\n\n"
            "Return the letter body as plain text (no subject line, no 'Dear Hiring Manager' unless that fits the style). "
            "3 paragraphs max. Sign with the candidate's name."
        )
        return (await self.llm.chat(prompt, temperature=0.5)).strip()


def _render(body_md: str) -> tuple[bytes, bytes]:
    html = f"<html><body style='font-family:system-ui;max-width:720px;margin:48px auto;line-height:1.5'>{md.markdown(body_md)}</body></html>"
    pdf = weasyprint.HTML(string=html).write_pdf()
    doc = Document()
    for line in body_md.split("\n"):
        if line.strip() == "":
            doc.add_paragraph("")
        elif line.startswith("# "):
            doc.add_heading(line[2:], level=1)
        else:
            doc.add_paragraph(line)
    buf = io.BytesIO()
    doc.save(buf)
    return pdf, buf.getvalue()
