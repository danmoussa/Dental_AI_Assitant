"""The dentist brief: structured output the dentist can read in 10 seconds.

Why a validated model (pydantic) instead of free text: the LLM fills in fields, and code
checks them (length, allowed urgency values, no patient identifiers) before anything is sent.
"""

from __future__ import annotations

import re
import uuid
from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from chairside.guardrails import redact_phi

Urgency = Literal["now", "today", "this_week"]
MAX_WORDS = 50
_CHART = re.compile(r"^[A-Za-z0-9-]{3,20}$")


class DentistBrief(BaseModel):
    id: str = Field(default_factory=lambda: uuid.uuid4().hex[:8])
    created_utc: str = Field(default_factory=lambda: datetime.now(UTC).isoformat(timespec="seconds"))
    situation: str = Field(description="One line: what is happening.")
    needed: str = Field(description="The decision needed from the dentist (a yes/no or a choice).")
    urgency: Urgency
    chart_number: str | None = Field(default=None, description="Chart number only. Never a name.")
    redactions: list[str] = Field(default_factory=list, description="Identifier types removed.")

    @field_validator("situation", "needed")
    @classmethod
    def _clean(cls, v: str) -> str:
        v = " ".join(v.split())
        if not v:
            raise ValueError("must not be empty")
        return v

    @field_validator("chart_number")
    @classmethod
    def _chart(cls, v: str | None) -> str | None:
        if v is None or v.strip() == "":
            return None
        v = v.strip()
        if not _CHART.match(v):
            raise ValueError("chart_number must be 3-20 letters, digits or dashes (no names)")
        return v

    @classmethod
    def build(cls, situation: str, needed: str, urgency: Urgency, chart_number: str | None = None) -> DentistBrief:
        """Create a brief with identifiers stripped and the length capped."""
        s, n = redact_phi(situation), redact_phi(needed)
        situation_clean = _trim_words(s.text, MAX_WORDS - min(len(n.text.split()), 20))
        needed_clean = _trim_words(n.text, 20)
        return cls(
            situation=situation_clean,
            needed=needed_clean,
            urgency=urgency,
            chart_number=chart_number,
            redactions=sorted(set(s.found + n.found)),
        )

    def to_markdown(self) -> str:
        urgency = {"now": "NOW", "today": "Today", "this_week": "This week"}[self.urgency]
        chart = f" | Chart {self.chart_number}" if self.chart_number else ""
        return (
            f"**Situation:** {self.situation}\n"
            f"**Needed:** {self.needed}\n"
            f"**Urgency:** {urgency}{chart}"
        )

    def word_count(self) -> int:
        return len(self.situation.split()) + len(self.needed.split())


def _trim_words(text: str, limit: int) -> str:
    words = text.split()
    return text if len(words) <= limit else " ".join(words[:limit]) + "..."
