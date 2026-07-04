"""Profile service.

Owns the *single* candidate profile. On first resume upload it creates the
profile, parses the resume, infers signals, and seeds the parsed_json /
inferred fields. Subsequent uploads overwrite the structured content but
keep the profile id stable.
"""

from __future__ import annotations

from app.core.logging import get_logger
from app.domain.repositories import PreferencesRepository, ProfileRepository
from app.infrastructure.llm.base import LLMProvider
from app.infrastructure.storage.base import Storage
from app.services.parser import ResumeParser
from app.domain.preferences import Preferences
from app.domain.resume import Resume, ResumeInference

log = get_logger("services.profile")


class ProfileService:
    def __init__(
        self,
        profiles: ProfileRepository,
        prefs: PreferencesRepository,
        llm: LLMProvider,
        storage: Storage,
    ) -> None:
        self.profiles = profiles
        self.prefs = prefs
        self.llm = llm
        self.storage = storage
        self.parser = ResumeParser(llm)

    async def upload_resume(self, *, data: bytes, filename: str) -> dict:
        """Full pipeline: extract → parse → infer → persist.

        Returns the inferred/parsed JSON dicts for the API to surface to the UI.
        """
        text = self.parser.extract_text(data, filename)
        if not text.strip():
            raise ValueError("could not extract any text from the uploaded file")

        resume = await self.parser.parse(text)
        inference = await self.parser.infer(text, resume)

        profile = await self.profiles.upsert(
            full_name=resume.personal.full_name,
            email=str(resume.personal.email),
            summary=resume.summary or None,
        )
        await self.profiles.set_resume(
            raw_text=text,
            parsed=resume.model_dump(mode="json"),
            inferred=inference.model_dump(mode="json"),
        )
        # Seed the resume file too (storage)
        safe_name = filename.replace("/", "_").replace("\\", "_")
        key = f"resumes/{profile.id}/{safe_name}"
        await self.storage.put_bytes(key, data)

        log.info("resume ingested", profile_id=str(profile.id), filename=filename)
        return {
            "parsed": resume.model_dump(mode="json"),
            "inferred": inference.model_dump(mode="json"),
        }

    async def get_state(self) -> dict:
        profile = await self.profiles.get()
        prefs = await self.prefs.get()
        if not profile:
            return {"profile": None, "preferences": Preferences().model_dump(mode="json")}
        return {
            "profile": {
                "id": str(profile.id),
                "full_name": profile.full_name,
                "email": profile.email,
                "summary": profile.summary,
                "parsed": profile.parsed_json,
                "inferred": profile.inferred,
                "updated_at": profile.updated_at.isoformat(),
            },
            "preferences": prefs.data,
        }

    async def update_preferences(self, data: dict) -> dict:
        # Validate the incoming blob via the Pydantic model.
        validated = Preferences.model_validate(data).model_dump(mode="json")
        prefs = await self.prefs.update(validated)
        return prefs.data
