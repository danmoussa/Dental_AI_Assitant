"""The ChairSide MCP server: the heart of the project.

MCP (Model Context Protocol) is a standard way to give any AI client tools and data.
Write the tool once here; Claude Desktop, Claude Code, VS Code Copilot and Copilot Studio
can all use it, under the same rules and logging.

What this server exposes (the three MCP building blocks):

TOOLS (actions the AI can call)
  search_guidelines       RAG search over the office's approved protocols (read-only)
  check_request           guardrails: strips patient identifiers, flags diagnosis requests
  create_dentist_brief    turns a messy problem into a validated 3-line brief
  send_brief_to_dentist   posts the brief to Teams, only after a human confirms
  log_feedback            records thumbs up/down so answers improve over time

RESOURCES (read-only data the client can open)
  guideline://index       list of protocol documents
  guideline://{name}      one full protocol document
  chairside://policy      the rules ChairSide follows

PROMPTS (reusable templates a user can pick in the client)
  answer_from_guidelines  "answer this question only from the protocols, with citations"
  dentist_brief           "turn these notes into a dentist brief"
"""

from __future__ import annotations

import json
import urllib.request
from pathlib import Path

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import BaseModel, Field
from starlette.requests import Request
from starlette.responses import JSONResponse

from chairside import __version__
from chairside.briefs import DentistBrief, Urgency
from chairside.config import Settings, get_settings
from chairside.guardrails import DIAGNOSIS_REFUSAL, asks_for_diagnosis, redact_phi
from chairside.knowledge.store import KnowledgeStore, get_store
from chairside.observability import track

INSTRUCTIONS = """\
ChairSide helps dental assistants follow their office's own protocols and reach the dentist quickly.
Rules: answer only from search_guidelines results and cite the source file; if nothing matches, say
"I don't know, ask the dentist or office manager". Never diagnose or choose treatment. Never put a
patient's name or contact details in any tool call; use the chart number. Before
send_brief_to_dentist, show the brief to the assistant and only send with confirm=true after they agree.
"""

POLICY = """\
# ChairSide policy

1. Grounded answers: answer only from the office's approved protocols, and cite the file.
2. Say "I don't know" when the protocols don't cover it.
3. No diagnosis, no treatment or medication decisions. The dentist decides.
4. Minimum necessary data: chart number only. No names, phone numbers, emails, dates of birth.
5. Human in the loop: a person confirms before anything is sent to the dentist.
6. Every tool call is logged (tool name, duration, outcome) without patient identifiers.
"""


class Passage(BaseModel):
    source: str = Field(description="File the passage came from. Cite this.")
    title: str
    heading: str
    text: str
    score: float


class SearchResult(BaseModel):
    query: str = Field(description="The query after identifiers were removed.")
    passages: list[Passage]
    note: str = ""


class CheckResult(BaseModel):
    clean_text: str
    identifiers_removed: list[str]
    asks_for_diagnosis: bool
    guidance: str


class BriefResult(BaseModel):
    brief: DentistBrief
    markdown: str = Field(description="Show this to the assistant before sending.")


class SendResult(BaseModel):
    sent: bool
    mode: str = Field(description="'preview', 'dry_run' or 'teams'")
    message: str
    markdown: str


class FeedbackResult(BaseModel):
    saved: bool
    where: str


def build_server(store: KnowledgeStore | None = None, settings: Settings | None = None) -> MCPServer:
    """Create the server. Tests pass their own store/settings; production uses env settings."""
    settings = settings or get_settings()
    store = store or get_store(settings)

    mcp = MCPServer(
        name="chairside",
        title="ChairSide dental office assistant",
        instructions=INSTRUCTIONS,
        version=__version__,
    )

    # ---------------------------------------------------------------- tools

    @mcp.tool(
        title="Search office guidelines",
        annotations=ToolAnnotations(read_only_hint=True, open_world_hint=False),
    )
    def search_guidelines(query: str, top: int = 3) -> SearchResult:
        """Search the office's approved protocols (sterilization, scheduling, insurance,
        escalation, supplies, emergencies). Returns the best passages with their source file.
        Answer ONLY from these passages and cite the source."""
        top = max(1, min(top, 8))
        clean = redact_phi(query)
        with track("tool.search_guidelines", top=top, redacted=clean.found) as t:
            hits = store.search(clean.text, top=top)
            t["hits"] = len(hits)
        note = ""
        if asks_for_diagnosis(query):
            note = DIAGNOSIS_REFUSAL
        elif not hits:
            note = "No protocol matched. Say you don't know and suggest asking the dentist or office manager."
        return SearchResult(
            query=clean.text,
            passages=[Passage(**h.__dict__) for h in hits],
            note=note,
        )

    @mcp.tool(
        title="Check a request against ChairSide's guardrails",
        annotations=ToolAnnotations(read_only_hint=True, open_world_hint=False),
    )
    def check_request(text: str) -> CheckResult:
        """Strip patient identifiers (names, phones, emails, DOB, SSN) and detect requests for
        a diagnosis or treatment decision. Call this on free text before storing or sending it."""
        clean = redact_phi(text)
        diagnosis = asks_for_diagnosis(text)
        with track("tool.check_request", redacted=clean.found, diagnosis=diagnosis):
            pass
        guidance = DIAGNOSIS_REFUSAL if diagnosis else "OK to continue."
        if clean.changed:
            guidance += " Identifiers were removed; use the chart number instead."
        return CheckResult(
            clean_text=clean.text,
            identifiers_removed=clean.found,
            asks_for_diagnosis=diagnosis,
            guidance=guidance,
        )

    @mcp.tool(
        title="Create a dentist brief",
        annotations=ToolAnnotations(read_only_hint=True, open_world_hint=False),
    )
    def create_dentist_brief(
        situation: str,
        needed: str,
        urgency: Urgency,
        chart_number: str | None = None,
    ) -> BriefResult:
        """Turn an assistant's description into a brief the dentist reads in 10 seconds.
        situation: one line on what's happening. needed: the decision wanted (yes/no or a choice).
        urgency: now | today | this_week. chart_number: chart number only, never a name.
        Patient identifiers are removed automatically. Show the result before sending it."""
        with track("tool.create_dentist_brief", urgency=urgency) as t:
            try:
                brief = DentistBrief.build(situation, needed, urgency, chart_number)
            except ValueError as exc:
                raise ToolError(f"Brief not valid: {exc}") from exc
            t["redacted"] = brief.redactions
            t["words"] = brief.word_count()
        return BriefResult(brief=brief, markdown=brief.to_markdown())

    @mcp.tool(
        title="Send a brief to the dentist",
        annotations=ToolAnnotations(read_only_hint=False, destructive_hint=False, open_world_hint=True),
    )
    def send_brief_to_dentist(
        situation: str,
        needed: str,
        urgency: Urgency,
        chart_number: str | None = None,
        confirm: bool = False,
    ) -> SendResult:
        """Send a dentist brief to the dentist's Teams chat.
        Human in the loop: with confirm=false (default) this only returns a preview.
        Call again with confirm=true ONLY after the assistant has read the preview and agreed."""
        brief = DentistBrief.build(situation, needed, urgency, chart_number)
        md = brief.to_markdown()
        with track("tool.send_brief_to_dentist", confirm=confirm, urgency=urgency) as t:
            if not confirm:
                t["mode"] = "preview"
                return SendResult(sent=False, mode="preview", markdown=md,
                                  message="Preview only. Ask the assistant to confirm, then call again with confirm=true.")
            if not settings.teams_webhook_url:
                t["mode"] = "dry_run"
                return SendResult(sent=False, mode="dry_run", markdown=md,
                                  message="TEAMS_WORKFLOW_WEBHOOK_URL is not set, so nothing was sent (dry run).")
            _post_to_teams(settings.teams_webhook_url, brief)
            t["mode"] = "teams"
        return SendResult(sent=True, mode="teams", markdown=md, message="Sent to the dentist in Teams.")

    @mcp.tool(
        title="Record feedback on an answer",
        annotations=ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=False,
                                    open_world_hint=False),
    )
    def log_feedback(question: str, helpful: bool, note: str = "") -> FeedbackResult:
        """Record whether an answer helped (thumbs up/down) so the team can fix protocols or prompts.
        Identifiers are removed before saving."""
        record = {
            "question": redact_phi(question).text,
            "helpful": helpful,
            "note": redact_phi(note).text,
        }
        path = Path(settings.feedback_file)
        with track("tool.log_feedback", helpful=helpful):
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(record) + "\n")
        return FeedbackResult(saved=True, where=str(path))

    # ------------------------------------------------------------ resources

    @mcp.resource("guideline://index", title="Protocol documents", mime_type="application/json")
    def guideline_index() -> str:
        """The list of approved protocol documents."""
        return json.dumps(store.list_documents())

    @mcp.resource("guideline://{name}", title="One protocol document", mime_type="text/markdown")
    def guideline_document(name: str) -> str:
        """The full text of one protocol document, e.g. guideline://scheduling-rules.md"""
        text = store.get_document(name)
        if text is None:
            raise ValueError(f"No protocol named {name!r}. Read guideline://index for the list.")
        return text

    @mcp.resource("chairside://policy", title="ChairSide policy", mime_type="text/markdown")
    def policy() -> str:
        """The rules ChairSide follows."""
        return POLICY

    # -------------------------------------------------------------- prompts

    @mcp.prompt(title="Answer from the office protocols")
    def answer_from_guidelines(question: str) -> str:
        """Answer a question using only the office's protocols, with citations."""
        return (
            f"Question from a dental assistant: {question}\n\n"
            "1. Call search_guidelines with the question.\n"
            "2. Answer in 3 sentences or fewer, using only the returned passages.\n"
            "3. End with 'Source: <file name>'.\n"
            "4. If nothing matches, say you don't know and suggest asking the dentist."
        )

    @mcp.prompt(title="Write a dentist brief")
    def dentist_brief(notes: str) -> str:
        """Turn an assistant's notes into a dentist brief."""
        return (
            f"Assistant's notes: {notes}\n\n"
            "Call create_dentist_brief. Situation = one line. Needed = the decision wanted. "
            "Pick urgency now/today/this_week. Use the chart number, never the name. "
            "Show the brief and ask 'Send it?' before calling send_brief_to_dentist with confirm=true."
        )

    # --------------------------------------------------------- health check

    @mcp.custom_route("/health", methods=["GET"])
    async def health(request: Request) -> JSONResponse:
        """Plain web endpoint for Azure health probes (MCP itself lives at /mcp)."""
        return JSONResponse({"status": "healthy", "version": __version__})

    return mcp


def _post_to_teams(url: str, brief: DentistBrief) -> None:
    """Post an Adaptive Card to a Teams Workflows ("When a Teams webhook request is received") URL."""
    card = {
        "type": "message",
        "attachments": [{
            "contentType": "application/vnd.microsoft.card.adaptive",
            "content": {
                "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
                "type": "AdaptiveCard",
                "version": "1.4",
                "body": [
                    {"type": "TextBlock", "text": f"ChairSide brief ({brief.urgency.replace('_', ' ')})",
                     "weight": "Bolder", "size": "Medium"},
                    {"type": "FactSet", "facts": [
                        {"title": "Situation", "value": brief.situation},
                        {"title": "Needed", "value": brief.needed},
                        {"title": "Chart", "value": brief.chart_number or "-"},
                    ]},
                ],
            },
        }],
    }
    request = urllib.request.Request(
        url, data=json.dumps(card).encode(), headers={"Content-Type": "application/json"}, method="POST"
    )
    with urllib.request.urlopen(request, timeout=10) as response:
        if response.status >= 300:
            raise ToolError(f"Teams webhook returned HTTP {response.status}")
