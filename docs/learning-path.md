# Learning path: job descriptions → concepts → files

Learn in this order. Each step is one or two sittings. Open the file, read the comments at the top, run the command.

| # | Concept | Open this | Run this | You can now say |
| --- | --- | --- | --- | --- |
| 1 | What the product does | `README.md`, `data/guidelines/` | — | "I start from a narrow, measurable problem." |
| 2 | RAG: chunking | `src/chairside/knowledge/chunking.py` | `python -m chairside.knowledge.ingest --dry-run` | "Documents are split into cited chunks." |
| 3 | RAG: search | `src/chairside/knowledge/store.py` | `pytest tests/test_knowledge.py -v` | "Keyword (BM25) locally, hybrid vector + keyword in Azure, behind one interface." |
| 4 | Guardrails | `src/chairside/guardrails.py` | `pytest tests/test_guardrails_and_briefs.py -v` | "Identifiers are stripped and diagnosis is refused in code." |
| 5 | Structured output | `src/chairside/briefs.py` | same as 4 | "The LLM fills fields; Pydantic validates them." |
| 6 | **MCP** | `src/chairside/mcp_server/server.py` | `pytest tests/test_mcp_server.py -v`, then the Inspector (README) | "Tools, resources and prompts, with annotations and a human-confirm step." |
| 7 | Agent loop | `src/chairside/agent/azure_openai_agent.py` | `pytest tests/test_agent.py -v` | "An agent is an LLM in a loop choosing tools, with a step limit." |
| 8 | Agent framework | `src/chairside/agent/claude_agent.py` | (needs API key) | "The SDK runs the loop; I control tools and turns." |
| 9 | Skills | `.claude/skills/*/SKILL.md` | open the folder in Claude Code | "Skills are versioned Markdown workflows loaded on demand." |
| 10 | Evals | `evals/run_evals.py` | `python evals/run_evals.py --verbose` | "Evals gate the build, like regression tests for AI." |
| 11 | Observability | `src/chairside/observability.py` | watch the JSON logs while running the server | "Every tool call is traced with duration and outcome." |
| 12 | Containers | `Dockerfile` | `docker build -t chairside-mcp .` | "Same container on my laptop and in Azure." |
| 13 | CI/CD | `.github/workflows/` | push a branch, open a PR | "Tests and evals run on every PR; deploy uses OIDC and an approval gate." |
| 14 | Infrastructure as code | `infra/main.bicep` | see `docs/deploy.md` | "Managed identities and least-privilege RBAC; no keys." |
| 15 | Low-code front end | `copilot-studio/README.md` | — | "Copilot Studio calls the same MCP tools inside Teams." |
| 16 | Business data | `dataverse/README.md` | — | "Dataverse stores briefs with security roles and audit." |

## Job description coverage

| Role you applied for | What they ask for | Where ChairSide shows it |
| --- | --- | --- |
| Encore Global, AI Workflow Architect | AI inside real human workflows | Dentist brief + human confirm step (`send_brief_to_dentist`), agent loop |
| Accenture, Enterprise AI Transformation Manager | Strategy, delivery, adoption, Responsible AI, ROI | Success metrics in README, evals, `docs/responsible-ai.md`, phased "what's next" |
| JSSI, Director AI First Engineering | Production-quality AI engineering, teams, standards | Tests, evals in CI, `CLAUDE.md` team rules, observability, runbook |
| Tanisha Systems, Full Stack Microsoft AI Architect | Azure OpenAI, AI Search, Foundry, integration | `knowledge/`, `azure_openai_agent.py`, `infra/main.bicep` |
| Walgreens, Principal Systems Engineer (Power Platform) | Governance, ALM, security | Copilot Studio + Dataverse folders, environments/ALM in `docs/deploy.md`, DLP notes |
| DCFS, Solution Architect (D365 / Power Platform / Azure) | Architecture, regulated data | `docs/architecture.md`, data minimization, Dataverse schema |
| Mainz Brady, Senior M365 Administrator (Copilot/agents) | Governing Copilot and agents | Entra sign-in, least-privilege tools, `docs/responsible-ai.md` governance checklist |
