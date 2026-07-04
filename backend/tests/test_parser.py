"""Tests for the resume parser's text extraction step (no LLM needed)."""

from __future__ import annotations

from app.services.parser import ResumeParser


def test_extract_text_txt():
    out = ResumeParser.extract_text(b"hello world", "resume.txt")
    assert "hello" in out


def test_extract_text_unknown_extension_falls_back_to_utf8():
    out = ResumeParser.extract_text("just some text".encode("utf-8"), "resume.unknown")
    assert "just" in out


def test_extract_text_handles_invalid_pdf_bytes():
    # Garbage bytes — should not raise, returns empty string.
    out = ResumeParser.extract_text(b"\x00\x01\x02not-a-pdf", "resume.pdf")
    assert isinstance(out, str)


def test_extract_text_handles_invalid_docx_bytes():
    out = ResumeParser.extract_text(b"not a real docx", "resume.docx")
    assert isinstance(out, str)
