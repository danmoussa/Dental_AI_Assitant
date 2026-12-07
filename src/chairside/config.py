"""Settings, read from environment variables.

Why environment variables: the same code runs on your laptop, in a container and in Azure.
Only the settings change. Secrets never live in code (see .env.example).
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


@dataclass(frozen=True)
class Settings:
    # Where the office documents live when running without Azure AI Search.
    guidelines_dir: Path = field(
        default_factory=lambda: Path(_env("CHAIRSIDE_GUIDELINES_DIR") or REPO_ROOT / "data" / "guidelines")
    )
    # "local" = built-in keyword search over guidelines_dir (no cloud needed).
    # "azure" = Azure AI Search index (production).
    knowledge_backend: str = field(default_factory=lambda: _env("CHAIRSIDE_KNOWLEDGE_BACKEND", "local"))

    # Azure AI Search
    search_endpoint: str = field(default_factory=lambda: _env("SEARCH_ENDPOINT"))
    search_index: str = field(default_factory=lambda: _env("SEARCH_INDEX", "guidelines"))

    # Azure OpenAI
    openai_endpoint: str = field(default_factory=lambda: _env("AZURE_OPENAI_ENDPOINT"))
    openai_api_version: str = field(default_factory=lambda: _env("AZURE_OPENAI_API_VERSION", "2024-10-21"))
    chat_deployment: str = field(default_factory=lambda: _env("AZURE_OPENAI_CHAT_DEPLOYMENT", "chairside-chat"))
    embed_deployment: str = field(default_factory=lambda: _env("AZURE_OPENAI_EMBED_DEPLOYMENT", "chairside-embed"))

    # Sending briefs to the dentist (a Teams Workflows webhook). Empty = dry run only.
    teams_webhook_url: str = field(default_factory=lambda: _env("TEAMS_WORKFLOW_WEBHOOK_URL"))

    # Where feedback is written when Dataverse isn't configured.
    feedback_file: Path = field(
        default_factory=lambda: Path(_env("CHAIRSIDE_FEEDBACK_FILE") or REPO_ROOT / ".data" / "feedback.jsonl")
    )

    # Monitoring
    appinsights_connection_string: str = field(
        default_factory=lambda: _env("APPLICATIONINSIGHTS_CONNECTION_STRING")
    )


def get_settings() -> Settings:
    return Settings()
