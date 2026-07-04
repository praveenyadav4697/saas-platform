"""Resume tailoring service.

Loads the latest base resume, asks the LLM to rewrite it for a specific job,
records what changed (so the UI can show a diff), and renders PDF + DOCX.
"""

from __future__ import annotations

import io
import json
import uuid
from typing import Any

import weasyprint
from docx import Document

from app.core.logging import get_logger
from app.domain.repositories import JobRepository, ProfileRepository, ResumeRepository
from app.infrastructure.llm.base import LLMProvider
from app.infrastructure.storage.base import Storage

log = get_logger("services.tailoring")


class TailoringService:
    def __init__(
        self,
        profiles: ProfileRepository,
        jobs: JobRepository,
        resumes: ResumeRepository,
        llm: LLMProvider,
        storage: Storage,
    ) -> None:
        self.profiles = profiles
        self.jobs = jobs
        self.resumes = resumes
        self.llm = llm
        self.storage = storage

    async def tailor(self, job_id: str) -> dict:
        profile = await self.profiles.get()
        if not profile:
            raise RuntimeError("upload a resume first")
        job = await self.jobs.get(job_id)  # type: ignore[arg-type]
        if not job:
            raise KeyError(job_id)

        base = await self.resumes.latest_base()
        base_json = base.body_json if base and base.body_json else (profile.parsed_json or {})
        if not base_json:
            raise RuntimeError("no parsed resume to tailor from")

        tailored = await self._rewrite(base_json, job)
        diff = _diff_summarize(base_json, tailored)

        # Render to PDF + DOCX
        pdf_bytes, docx_bytes = _render(tailored)
        prof_id = profile.id
        suffix = uuid.uuid4().hex[:8]
        pdf_key = f"resumes/{prof_id}/{job.id}/tailored-{suffix}.pdf"
        docx_key = f"resumes/{prof_id}/{job.id}/tailored-{suffix}.docx"
        await self.storage.put_bytes(pdf_key, pdf_bytes, "application/pdf")
        await self.storage.put_bytes(docx_key, docx_bytes, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")

        ats = _ats_score(tailored, job.description)
        version = await self.resumes.create(
            profile_id=prof_id,
            parent_version_id=base.id if base else None,
            job_id=job.id,
            label=f"Tailored for {job.title} @ {job.company}",
            body_json=tailored,
            diff_summary=diff,
            ats_score=ats,
            pdf_key=pdf_key,
            docx_key=docx_key,
        )
        return {
            "id": str(version.id),
            "pdf_url": self.storage.public_path(pdf_key),
            "docx_url": self.storage.public_path(docx_key),
            "diff": diff,
            "ats_score": ats,
        }

    async def _rewrite(self, base: dict, job) -> dict:
        prompt = (
            "Rewrite the candidate's resume to be tailored for the following job. "
            "Keep all facts truthful — DO NOT fabricate experience, skills, or projects. "
            "Optimize for the job's keywords, reorder skills so the most relevant are first, "
            "rewrite the summary to mirror the role's scope, and pick 2-3 most relevant "
            "projects to lead with. Return the same JSON shape as the input but with the "
            "tailored text.\n\n"
            f"JOB TITLE: {job.title}\n"
            f"COMPANY: {job.company}\n"
            f"JD (first 4000 chars):\n{job.description[:4000]}\n\n"
            f"BASE RESUME JSON:\n{json.dumps(base)[:12000]}"
        )
        schema = {
            "type": "object",
            "properties": {
                "personal": {"type": "object"},
                "summary": {"type": "string"},
                "experience": {"type": "array"},
                "skills": {"type": "array", "items": {"type": "string"}},
                "technical": {"type": "array", "items": {"type": "string"}},
                "projects": {"type": "array"},
                "education": {"type": "array"},
                "certifications": {"type": "array"},
                "languages": {"type": "array", "items": {"type": "string"}},
                "awards": {"type": "array", "items": {"type": "string"}},
                "publications": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["personal", "summary", "skills", "technical", "experience"],
        }
        out = await self.llm.structured(prompt, schema)
        return out


# ---- helpers ----
def _diff_summarize(before: dict, after: dict) -> dict:
    """Section-level diff summary. Used for the UI badge + history."""
    diff: dict[str, Any] = {"summary_changed": before.get("summary") != after.get("summary")}
    diff["skills_added"] = sorted(set(after.get("skills", []) or []) - set(before.get("skills", []) or []))
    diff["skills_removed"] = sorted(set(before.get("skills", []) or []) - set(after.get("skills", []) or []))
    diff["tech_reordered"] = (before.get("technical", []) or []) != (after.get("technical", []) or [])
    diff["projects_reordered"] = (before.get("projects", []) or []) != (after.get("projects", []) or [])
    diff["summary"] = after.get("summary", "")
    return diff


def _render(resume: dict) -> tuple[bytes, bytes]:
    """Render the tailored resume to PDF and DOCX.

    The output is deliberately simple — single column, system fonts. If you
    need a fancier template, swap this function and nothing else changes.
    """
    html = _html(resume)
    pdf_bytes = weasyprint.HTML(string=html).write_pdf()
    docx_bytes = _docx(resume)
    return pdf_bytes, docx_bytes


def _html(resume: dict) -> str:
    p = resume.get("personal", {})
    contact = " · ".join(
        x for x in [p.get("email"), p.get("phone"), p.get("location"), *p.get("links", [])] if x
    )
    parts = [
        f"<h1 style='margin-bottom:0'>{p.get('full_name','')}</h1>",
        f"<p style='color:#555;margin-top:2px'>{contact}</p>",
        f"<h2>Summary</h2><p>{resume.get('summary','')}</p>",
        "<h2>Skills</h2><p>" + ", ".join(resume.get("skills", []) or []) + "</p>",
        "<h2>Technical</h2><p>" + ", ".join(resume.get("technical", []) or []) + "</p>",
        "<h2>Experience</h2>",
    ]
    for exp in resume.get("experience", []) or []:
        dates = f"{exp.get('start','')} – {exp.get('end') or 'present'}"
        parts.append(
            f"<h3>{exp.get('title','')} · {exp.get('company','')} <span style='color:#888;font-weight:normal'>({dates})</span></h3>"
        )
        for b in exp.get("bullets", []) or []:
            parts.append(f"<ul><li>{b}</li></ul>")
    if resume.get("projects"):
        parts.append("<h2>Projects</h2>")
        for proj in resume["projects"]:
            parts.append(f"<h3>{proj.get('name','')}</h3><p>{proj.get('description','')}</p>")
    if resume.get("education"):
        parts.append("<h2>Education</h2>")
        for edu in resume["education"]:
            parts.append(
                f"<p><b>{edu.get('degree','')}</b> — {edu.get('institution','')} "
                f"<span style='color:#888'>({edu.get('start','')} – {edu.get('end','')})</span></p>"
            )
    return "<html><body style='font-family:system-ui;max-width:780px;margin:32px auto'>" + "".join(parts) + "</body></html>"


def _docx(resume: dict) -> bytes:
    doc = Document()
    p = resume.get("personal", {})
    doc.add_heading(p.get("full_name", ""), level=0)
    contact = " · ".join(
        x for x in [p.get("email"), p.get("phone"), p.get("location"), *p.get("links", [])] if x
    )
    if contact:
        doc.add_paragraph(contact)
    if resume.get("summary"):
        doc.add_heading("Summary", level=1)
        doc.add_paragraph(resume["summary"])
    if resume.get("skills"):
        doc.add_heading("Skills", level=1)
        doc.add_paragraph(", ".join(resume["skills"]))
    if resume.get("technical"):
        doc.add_heading("Technical", level=1)
        doc.add_paragraph(", ".join(resume["technical"]))
    if resume.get("experience"):
        doc.add_heading("Experience", level=1)
        for exp in resume["experience"]:
            doc.add_heading(f"{exp.get('title','')} — {exp.get('company','')}", level=2)
            dates = f"{exp.get('start','')} – {exp.get('end') or 'present'}"
            doc.add_paragraph(dates)
            for b in exp.get("bullets", []) or []:
                doc.add_paragraph(b, style="List Bullet")
    if resume.get("projects"):
        doc.add_heading("Projects", level=1)
        for proj in resume["projects"]:
            doc.add_heading(proj.get("name", ""), level=2)
            doc.add_paragraph(proj.get("description", ""))
    if resume.get("education"):
        doc.add_heading("Education", level=1)
        for edu in resume["education"]:
            doc.add_paragraph(f"{edu.get('degree','')} — {edu.get('institution','')}")
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _ats_score(resume: dict, jd: str) -> float:
    """Rough local ATS score after tailoring. Mirrors matching._ats_score."""
    import re

    jd_norm = jd.lower()
    jd_keywords = set(re.findall(r"[a-z][a-z0-9+#\.]{2,}", jd_norm))
    resume_kw_text = " ".join(resume.get("skills", []) or []) + " " + " ".join(resume.get("technical", []) or [])
    resume_kw = set(re.findall(r"[a-z][a-z0-9+#\.]{2,}", resume_kw_text.lower()))
    overlap = len(jd_keywords & resume_kw) / max(20, len(jd_keywords))
    return round(min(1.0, overlap), 4)
