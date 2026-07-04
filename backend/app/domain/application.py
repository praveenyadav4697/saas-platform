"""Application domain model.

`ApplicationState` is the canonical enum. The `tracker` service is the only
module allowed to transition states; everything else calls it.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field


class ApplicationState(str, Enum):
    saved = "saved"
    interested = "interested"
    resume_generated = "resume_generated"
    ready = "ready"
    applied = "applied"
    assessment = "assessment"
    interview = "interview"
    offer = "offer"
    rejected = "rejected"
    withdrawn = "withdrawn"


# Allowed forward transitions. Backwards transitions (e.g. interview → rejected)
# are allowed but must go through this same map.
ALLOWED_TRANSITIONS: dict[ApplicationState, set[ApplicationState]] = {
    ApplicationState.saved: {ApplicationState.interested, ApplicationState.resume_generated, ApplicationState.ready, ApplicationState.withdrawn},
    ApplicationState.interested: {ApplicationState.resume_generated, ApplicationState.ready, ApplicationState.withdrawn},
    ApplicationState.resume_generated: {ApplicationState.ready, ApplicationState.withdrawn},
    ApplicationState.ready: {ApplicationState.applied, ApplicationState.withdrawn},
    ApplicationState.applied: {
        ApplicationState.assessment,
        ApplicationState.interview,
        ApplicationState.rejected,
        ApplicationState.withdrawn,
    },
    ApplicationState.assessment: {ApplicationState.interview, ApplicationState.rejected, ApplicationState.withdrawn},
    ApplicationState.interview: {ApplicationState.offer, ApplicationState.rejected, ApplicationState.withdrawn},
    ApplicationState.offer: {ApplicationState.applied},  # allow "moved to another offer"
    ApplicationState.rejected: set(),
    ApplicationState.withdrawn: set(),
}


def can_transition(frm: ApplicationState, to: ApplicationState) -> bool:
    return to in ALLOWED_TRANSITIONS.get(frm, set())


class RecruiterContact(BaseModel):
    name: str | None = None
    email: str | None = None
    linkedin: str | None = None
    notes: str | None = None


class Application(BaseModel):
    job_id: str
    state: ApplicationState = ApplicationState.saved
    submitted_at: datetime | None = None
    external_ref: str | None = None
    recruiter_contact: RecruiterContact = Field(default_factory=RecruiterContact)
    notes: str | None = None
    follow_up_at: datetime | None = None
