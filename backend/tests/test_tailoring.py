"""Tests for the tailoring diff and renderer."""

from __future__ import annotations

from app.services.tailoring import _ats_score, _diff_summarize, _html, _docx


def test_diff_summarize_detects_changes():
    before = {
        "summary": "Backend engineer",
        "skills": ["python", "fastapi"],
        "technical": ["python", "fastapi", "postgres"],
        "projects": [{"name": "A"}],
    }
    after = {
        "summary": "Senior backend engineer with FastAPI + Postgres focus",
        "skills": ["python", "fastapi", "kubernetes"],
        "technical": ["kubernetes", "python", "fastapi", "postgres"],
        "projects": [{"name": "B"}],
    }
    diff = _diff_summarize(before, after)
    assert diff["summary_changed"] is True
    assert "kubernetes" in diff["skills_added"]
    assert diff["tech_reordered"] is True
    assert diff["projects_reordered"] is True


def test_html_render_contains_basics():
    resume = {
        "personal": {"full_name": "Jane Doe", "email": "jane@example.com", "phone": "555"},
        "summary": "Backend engineer",
        "skills": ["python", "postgres"],
        "technical": ["fastapi"],
        "experience": [
            {
                "title": "Senior",
                "company": "Acme",
                "start": "2020",
                "end": "present",
                "bullets": ["Built things"],
            }
        ],
        "projects": [],
        "education": [],
    }
    html = _html(resume)
    assert "Jane Doe" in html
    assert "jane@example.com" in html
    assert "python" in html
    assert "Built things" in html


def test_docx_render_contains_basics():
    resume = {
        "personal": {"full_name": "Jane Doe", "email": "jane@example.com"},
        "summary": "Backend engineer",
        "skills": ["python"],
        "technical": ["fastapi"],
        "experience": [
            {"title": "Senior", "company": "Acme", "start": "2020", "end": "present", "bullets": ["Built things"]}
        ],
        "projects": [],
        "education": [],
    }
    data = _docx(resume)
    assert isinstance(data, bytes)
    assert data[:2] == b"PK"  # docx is a zip


def test_ats_score_post_tailor_increases_with_keyword_match():
    jd = "python fastapi postgres kubernetes"
    before = {"skills": ["python"], "technical": []}
    after = {"skills": ["python", "fastapi", "postgres", "kubernetes"], "technical": ["python", "fastapi"]}
    assert _ats_score(after, jd) > _ats_score(before, jd)
