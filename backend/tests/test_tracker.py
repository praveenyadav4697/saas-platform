"""Tests for the application tracker state machine."""

from __future__ import annotations

import uuid

import pytest

from app.domain.application import ALLOWED_TRANSITIONS, ApplicationState, can_transition


def test_initial_transitions_from_saved():
    assert can_transition(ApplicationState.saved, ApplicationState.interested)
    assert can_transition(ApplicationState.saved, ApplicationState.ready)
    assert can_transition(ApplicationState.saved, ApplicationState.withdrawn)


def test_cannot_skip_to_applied_directly_from_saved():
    # You can only apply after you've prepared.
    assert not can_transition(ApplicationState.saved, ApplicationState.applied)


def test_reached_state_is_terminal():
    # Once rejected or withdrawn, no further transitions.
    for s in (ApplicationState.rejected, ApplicationState.withdrawn):
        assert ALLOWED_TRANSITIONS[s] == set()


def test_applied_can_reach_interview_or_rejected():
    assert can_transition(ApplicationState.applied, ApplicationState.interview)
    assert can_transition(ApplicationState.applied, ApplicationState.rejected)


def test_interview_to_offer_allowed():
    assert can_transition(ApplicationState.interview, ApplicationState.offer)
