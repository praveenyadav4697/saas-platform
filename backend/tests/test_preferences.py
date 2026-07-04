"""Tests for the preferences validator."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.domain.preferences import Preferences


def test_defaults_are_sane():
    p = Preferences()
    assert p.min_match_score == 0.5
    assert p.daily_application_target == 3
    assert p.remote == "any"
    assert p.weights["skill"] > 0


def test_min_salary_must_be_int_or_none():
    p = Preferences(min_salary=None)
    assert p.min_salary is None
    p = Preferences(min_salary=120000)
    assert p.min_salary == 120000


def test_remote_enum_constrained():
    with pytest.raises(ValidationError):
        Preferences(remote="in_person")  # type: ignore[arg-type]
