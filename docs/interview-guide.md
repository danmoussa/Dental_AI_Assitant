# Interview guide

Only say what you've actually done in this repo. If you haven't run a step yet, say "I've designed it this way" instead of "I built".

## One-liners

- **LLM:** "The reasoning engine: stateless text in, text out. The app supplies context and rules every call."
- **RAG:** "Search our documents first, then answer only from what we found, with a citation." (`knowledge/`)
- **Tool / function calling:** "A typed function the model can ask to run. The app runs it, not the model."
- **MCP:** "A standard plug between AI clients and tools. I wrote ChairSide's tools once; Claude, VS Code and Copilot Studio all use them." (`mcp_server/`)
- **Agent:** "An LLM in a loop choosing tools, with a step limit and guardrails." (`azure_openai_agent.py`)
- **Skill:** "A Markdown file of instructions an agent loads when the task matches." (`.claude/skills/`)
- **Evals:** "Regression tests for AI behavior. CI fails if retrieval hit-rate drops below 85%." (`evals/`)
- **Production-ready:** "Secure (Entra ID, managed identity, no keys), tested (tests + evals in CI), observable (traces), deployable (OIDC pipeline with approval), reversible (revisions), with a human accountable for clinical decisions."

## Walk the repo in 2 minutes

1. `README.md` map table: one folder per AI concept.
2. `mcp_server/server.py`: five tools, annotations, the `confirm` step on sending.
3. `tests/test_agent.py`: the agent loop tested with a fake LLM, so tests cost nothing.
4. `evals/run_evals.py`: quality gate in CI.
5. `infra/main.bicep`: managed identities and the exact roles each piece gets.

## Questions to expect

- *"Why MCP instead of a custom API?"* One contract for many AI clients; tool descriptions and schemas travel with the tools; same auth and logging everywhere.
- *"How do you stop hallucinations?"* Grounding (RAG with citations), "I don't know" when nothing matches, low temperature, evals.
- *"How do you handle PHI?"* Minimum necessary data, redaction in code, BAA, Entra ID, no identifiers in logs.
- *"What would you do next?"* Entra ID on `/mcp`, Dataverse for briefs, LLM-graded groundedness evals, Copilot Studio in Teams.
