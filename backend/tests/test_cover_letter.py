"""Tests for the cover letter renderer (no LLM)."""

from __future__ import annotations

from app.services.cover_letter import _render


def test_render_pdf_and_docx():
    body = "# Hello\n\nThis is a **bold** paragraph.\n\n- bullet one\n- bullet two"
    pdf, docx = _render(body)
    assert pdf[:4] == b"%PDF"
    assert docx[:2] == b"PK"
    assert len(pdf) > 100
    assert len(docx) > 100
