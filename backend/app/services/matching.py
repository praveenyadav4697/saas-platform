"""Job matching engine.

Computes sub-scores for skill / experience / technology / education / domain /
seniority / salary / location / ATS, blends them using the user's preference
weights, then asks the LLM to write a human-readable explanation. The
overall score is a 0..1 number; `priority` is bucketed for the dashboard.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from typing import Any

import numpy as np

from app.core.logging import get_logger
from app.domain.match import MatchResult, SubScores
from app.domain.repositories import JobRepository, MatchRepository, PreferencesRepository, ProfileRepository
from app.domain.preferences import Preferences
from app.infrastructure.llm.base import LLMProvider

log = get_logger("services.matching")


class MatchingService:
    def __init__(
        self,
        profiles: ProfileRepository,
        prefs: PreferencesRepository,
        jobs: JobRepository,
        matches: MatchRepository,
        llm: LLMProvider,
    ) -> None:
        self.profiles = profiles
        self.prefs = prefs
        self.jobs = jobs
        self.matches = matches
        self.llm = llm

    # ---- public API ----
    async def match_job(self, job_id: str) -> MatchResult | None:
        profile = await self.profiles.get()
        if not profile:
            return None
        job = await self.jobs.get(job_id)  # type: ignore[arg-type]
        if not job:
            return None
        prefs = Preferences.model_validate((await self.prefs.get()).data or {})

        resume = profile.parsed_json or {}
        inference = profile.inferred or {}

        sub = SubScores(
            skill=_skill_score(resume, job.description),
            experience=_experience_score(resume, inference, job.description),
            technology=_technology_score(resume, job.description),
            education=_education_score(resume, job.description),
            domain=_domain_score(inference, job.description),
            seniority=_seniority_score(inference, job.description),
            salary=_salary_score(prefs, job.salary_min, job.salary_max),
            location=_location_score(prefs, job.location or "", str(job.remote_type)),
            ats=_ats_score(resume, job.description),
        )
        overall = _weighted_overall(sub, prefs.weights)

        # Vector similarity as a sanity floor: cosine between resume-embedding and JD-embedding.
        try:
            jd_vec = np.array(await self.llm.embed(job.description[:8000]))
            resume_text = _resume_to_text(resume)[:8000]
            r_vec = np.array(await self.llm.embed(resume_text))
            cos = float(np.dot(jd_vec, r_vec) / (np.linalg.norm(jd_vec) * np.linalg.norm(r_vec) + 1e-9))
            # blend 30% semantic / 70% sub-scores to keep the rule-based signals dominant
            overall = round(0.7 * overall + 0.3 * max(0.0, min(1.0, (cos + 1) / 2)), 4)
        except Exception as exc:  # noqa: BLE001
            log.warning("embedding similarity skipped", error=str(exc))

        interview_p = _interview_probability(overall, sub.seniority, sub.experience)
        priority = _priority(overall, prefs.min_match_score)

        explanation = await self._explain(resume, job, sub, overall)

        await self.matches.upsert(
            job.id,  # type: ignore[arg-type]
            overall=overall,
            skill=sub.skill, experience=sub.experience, technology=sub.technology,
            education=sub.education, domain=sub.domain, seniority=sub.seniority,
            salary=sub.salary, location=sub.location, ats=sub.ats,
            interview_probability=interview_p,
            priority=priority,
            explanation=explanation,
        )

        return MatchResult(
            job_id=str(job.id),
            overall=overall,
            sub_scores=sub,
            interview_probability=interview_p,
            priority=priority,
            explanation=_as_pydantic_explanation(explanation),
        )

    async def _explain(self, resume: dict, job, sub: SubScores, overall: float) -> dict[str, Any]:
        prompt = (
            "Given the candidate's resume, the job description, and the sub-scores below, "
            "write a short explanation for the user: 1-2 sentence summary, 3-5 highlights "
            "(skills/tech that align well), 2-4 concerns (mismatches or risks), and one "
            "recommended next step. Reply in JSON with keys: summary, highlights, concerns, "
            "recommended_next_step.\n\n"
            f"SCORES (0..1):\n{sub.model_dump_json()}\n"
            f"OVERALL: {overall:.2f}\n\n"
            f"RESUME SUMMARY:\n{resume.get('summary', '')}\n"
            f"RESUME SKILLS: {', '.join(resume.get('skills', [])[:30])}\n"
            f"RESUME STACK: {', '.join(resume.get('technical', [])[:30])}\n\n"
            f"JOB: {job.title} @ {job.company}\n"
            f"LOCATION: {job.location or 'unknown'} ({job.remote_type})\n"
            f"DESCRIPTION (first 2000 chars):\n{job.description[:2000]}"
        )
        try:
            return await self.llm.structured(
                prompt,
                {
                    "type": "object",
                    "properties": {
                        "summary": {"type": "string"},
                        "highlights": {"type": "array", "items": {"type": "string"}},
                        "concerns": {"type": "array", "items": {"type": "string"}},
                        "recommended_next_step": {"type": ["string", "null"]},
                    },
                    "required": ["summary", "highlights", "concerns"],
                },
            )
        except Exception as exc:  # noqa: BLE001
            log.warning("explanation generation failed; using fallback", error=str(exc))
            return {
                "summary": f"Match score {overall:.0%} based on rule-based scoring.",
                "highlights": [],
                "concerns": [],
                "recommended_next_step": None,
            }


# ---- helpers ----
def _norm(s: str) -> str:
    return re.sub(r"[\s\-_/.]+", " ", s.lower()).strip()


def _tokens(skills: Iterable[str]) -> set[str]:
    out: set[str] = set()
    for s in skills:
        n = _norm(s)
        if n:
            out.add(n)
    return out


def _skill_score(resume: dict, jd: str) -> float:
    if not resume:
        return 0.0
    skills = _tokens(resume.get("skills", []) + resume.get("technical", []))
    if not skills:
        return 0.0
    jd_norm = _norm(jd)
    hits = sum(1 for s in skills if s in jd_norm)
    return round(min(1.0, hits / max(3, len(skills) * 0.4)), 4)


def _technology_score(resume: dict, jd: str) -> float:
    tech = _tokens(resume.get("technical", []))
    if not tech:
        return 0.0
    jd_norm = _norm(jd)
    hits = sum(1 for t in tech if t in jd_norm)
    return round(min(1.0, hits / max(2, len(tech) * 0.3)), 4)


def _experience_score(resume: dict, inference: dict, jd: str) -> float:
    yoe = float(inference.get("years_of_experience") or 0)
    if yoe <= 0:
        # rough fallback: 1 credit per experience item
        yoe = min(len(resume.get("experience", []) or []), 6)
    # look for a years-of-experience phrase in the JD
    m = re.search(r"(\d+)\+?\s*years", jd.lower())
    if m:
        need = int(m.group(1))
        if yoe >= need:
            return min(1.0, yoe / max(need, 1))
        return max(0.0, yoe / need) * 0.8
    return min(1.0, yoe / 8)


def _education_score(resume: dict, jd: str) -> float:
    jd_low = jd.lower()
    if "phd" in jd_low or "doctorate" in jd_low:
        for edu in resume.get("education", []) or []:
            deg = (edu.get("degree") or "").lower()
            if "phd" in deg or "doctor" in deg:
                return 1.0
        return 0.3
    if "master" in jd_low or "ms " in jd_low or "m.s." in jd_low:
        for edu in resume.get("education", []) or []:
            deg = (edu.get("degree") or "").lower()
            if "master" in deg or "ms" in deg or "m.s." in deg:
                return 1.0
        # bachelor is acceptable
        for edu in resume.get("education", []) or []:
            deg = (edu.get("degree") or "").lower()
            if "bachelor" in deg or "bs" in deg or "b.s." in deg:
                return 0.7
        return 0.4
    # generic "degree required" — having any degree is fine
    if "degree" in jd_low and resume.get("education"):
        return 0.8
    return 0.6  # no education requirement stated


def _domain_score(inference: dict, jd: str) -> float:
    domains = [d.lower() for d in (inference.get("domain_expertise") or [])]
    if not domains:
        return 0.5
    jd_low = jd.lower()
    hits = sum(1 for d in domains if d in jd_low)
    return round(min(1.0, hits / max(1, len(domains) * 0.4)), 4)


SENIORITY_RANK = {
    "intern": 1, "junior": 2, "mid": 3, "senior": 4, "staff": 5,
    "principal": 6, "manager": 5, "director": 7, "executive": 8,
}


def _seniority_score(inference: dict, jd: str) -> float:
    user_level = SENIORITY_RANK.get((inference.get("seniority") or "mid").lower(), 3)
    jd_low = jd.lower()
    target = 3
    for k, v in SENIORITY_RANK.items():
        if k in jd_low:
            target = v
            break
    diff = abs(user_level - target)
    return max(0.0, 1.0 - diff / 4.0)


def _salary_score(prefs: Preferences, smin: int | None, smax: int | None) -> float:
    if prefs.min_salary is None or (smin is None and smax is None):
        return 0.7  # unknown — neutral
    offered_min = smin or smax or 0
    offered_max = smax or offered_min
    if offered_min >= prefs.min_salary:
        return 1.0
    # partial credit
    if offered_max >= prefs.min_salary:
        return 0.7
    ratio = offered_max / max(prefs.min_salary, 1)
    return max(0.0, round(ratio, 4))


def _location_score(prefs: Preferences, loc: str, remote: str) -> float:
    if prefs.remote == "any":
        score = 0.7
    elif prefs.remote == remote:
        score = 1.0
    else:
        score = 0.3
    if prefs.preferred_cities and any(c.lower() in loc.lower() for c in prefs.preferred_cities):
        score = min(1.0, score + 0.1)
    if prefs.preferred_countries and any(c.lower() in loc.lower() for c in prefs.preferred_countries):
        score = min(1.0, score + 0.1)
    return round(score, 4)


def _ats_score(resume: dict, jd: str) -> float:
    """Heuristic: overlap of common keywords + presence of standard sections."""
    if not resume:
        return 0.0
    sections = ["summary", "experience", "skills", "education"]
    section_score = sum(0.15 for s in sections if resume.get(s))
    jd_norm = _norm(jd)
    jd_keywords = set(re.findall(r"[a-z][a-z0-9+#\.]{2,}", jd_norm))
    resume_kw_text = _norm(" ".join(resume.get("skills", []) + resume.get("technical", [])))
    resume_kw = set(re.findall(r"[a-z][a-z0-9+#\.]{2,}", resume_kw_text))
    overlap = len(jd_keywords & resume_kw) / max(20, len(jd_keywords))
    return round(min(1.0, section_score + 0.7 * overlap), 4)


def _weighted_overall(sub: SubScores, weights: dict[str, float]) -> float:
    total_w = sum(weights.values()) or 1.0
    score = (
        sub.skill * weights.get("skill", 0)
        + sub.experience * weights.get("experience", 0)
        + sub.technology * weights.get("technology", 0)
        + sub.education * weights.get("education", 0)
        + sub.domain * weights.get("domain", 0)
        + sub.seniority * weights.get("seniority", 0)
        + sub.salary * weights.get("salary", 0)
        + sub.location * weights.get("location", 0)
        + sub.ats * weights.get("ats", 0)
    ) / total_w
    return round(score, 4)


def _interview_probability(overall: float, seniority: float, experience: float) -> float:
    import math

    z = 4 * overall + 1.0 * seniority + 0.5 * experience - 2.5
    return round(1 / (1 + math.exp(-z)), 4)


def _priority(overall: float, min_score: float) -> str:
    if overall < min_score:
        return "low"
    if overall >= 0.75:
        return "high"
    if overall >= 0.55:
        return "medium"
    return "low"


def _resume_to_text(resume: dict) -> str:
    parts = [
        resume.get("summary", ""),
        "Skills: " + ", ".join(resume.get("skills", []) or []),
        "Technical: " + ", ".join(resume.get("technical", []) or []),
    ]
    for exp in resume.get("experience", []) or []:
        parts.append(f"{exp.get('title', '')} at {exp.get('company', '')}: {' '.join(exp.get('bullets', []) or [])}")
    return "\n".join(p for p in parts if p)


def _as_pydantic_explanation(d: dict[str, Any]):
    from app.domain.match import MatchExplanation

    return MatchExplanation(
        summary=d.get("summary", ""),
        highlights=d.get("highlights", []),
        concerns=d.get("concerns", []),
        recommended_next_step=d.get("recommended_next_step"),
    )
