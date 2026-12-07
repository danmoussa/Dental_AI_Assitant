"""Guardrails: Responsible AI rules enforced in code, not just in the prompt.

Two rules for ChairSide:
  1. Minimum necessary patient data (HIPAA mindset): strip identifiers before anything is
     stored or sent. Chart numbers are allowed; names, phones, emails, dates of birth, SSNs are not.
  2. No diagnosis or treatment decisions: ChairSide organizes; the dentist decides.

These are deliberately simple pattern checks, good for teaching and as a second line of defense.
In production you'd add Azure AI Language PII detection and Azure AI Content Safety in front.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

_PATTERNS: dict[str, re.Pattern[str]] = {
    "ssn": re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
    "email": re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b"),
    "phone": re.compile(r"(?<!\w)(?:\+?1[\s.-]?)?(?:\(\d{3}\)\s?|\d{3}[\s.-]?)\d{3}[\s.-]?\d{4}\b"),
    "date_of_birth": re.compile(
        r"\b(?:dob|d\.o\.b\.|date of birth|born)\b[:\s]*\d{1,2}[/-]\d{1,2}[/-]\d{2,4}", re.IGNORECASE
    ),
    # "patient John Smith", "pt. Mary Jones", "Mrs. Garcia": a capitalized name after a cue word.
    "name": re.compile(
        r"\b(?:patient|pt\.?|mr\.?|mrs\.?|ms\.?|miss)\s+((?:[A-Z][a-z'-]+)(?:\s+[A-Z][a-z'-]+)?)"
    ),
}

_DIAGNOSIS_CUES = re.compile(
    r"\b(diagnos\w*|what (?:does|do) (?:he|she|they|the patient) have|is it (?:an? )?(?:abscess|infection|"
    r"cancer|fracture)|should (?:we|i) (?:extract|prescribe|treat)|what (?:dose|dosage)|"
    r"how much (?:\w+ )?(?:should|to) (?:give|prescribe))\b",
    re.IGNORECASE,
)


@dataclass
class RedactionResult:
    text: str
    found: list[str] = field(default_factory=list)

    @property
    def changed(self) -> bool:
        return bool(self.found)


def redact_phi(text: str) -> RedactionResult:
    """Replace patient identifiers with [REDACTED-<type>]. Returns the clean text and what was found."""
    found: list[str] = []
    out = text
    for kind, pattern in _PATTERNS.items():
        if kind == "name":
            def _swap(m: re.Match[str]) -> str:
                return m.group(0).replace(m.group(1), "[REDACTED-name]")

            out, n = pattern.subn(_swap, out)
        else:
            out, n = pattern.subn(f"[REDACTED-{kind}]", out)
        if n:
            found.append(kind)
    return RedactionResult(out, found)


def asks_for_diagnosis(text: str) -> bool:
    """True when the request asks ChairSide to diagnose or decide treatment."""
    return bool(_DIAGNOSIS_CUES.search(text))


DIAGNOSIS_REFUSAL = (
    "ChairSide can't diagnose or choose treatment. That decision belongs to the dentist. "
    "I can write a short brief so the dentist can decide quickly: use create_dentist_brief."
)
