# ChairSide: Dental AI Assistant

AI enabled app to provide concise patient details from Assistant to Dentist. Minimizing call time for both parties.

ChairSide helps dental assistants in two ways:

1. **Answers "how do we do X here?"** from the office's own approved protocols, with the source cited.
2. **Writes a 3-line brief for the dentist** (situation, decision needed, urgency) that the dentist reads in 10 seconds and can answer in chat, so phone calls get short or disappear.

The center of the project is an **MCP server**: one set of tools that Claude, VS Code Copilot and Copilot Studio can all use.

> The protocols in `data/guidelines/` are **samples for a fictional office**, written for learning. They are not clinical guidance. ChairSide never diagnoses or recommends treatment.

---

## The 30-second version (say this in interviews)

> "ChairSide is an MCP server in Python that exposes RAG search over an office's protocols, guardrails that strip patient identifiers, and a structured 'dentist brief' tool with a human confirmation step. Agents built on Azure OpenAI or the Claude Agent SDK call those tools. It's tested with unit tests and retrieval evals in CI, deployed to Azure Container Apps through GitHub Actions with passwordless OIDC, and the infrastructure is Bicep with managed identities and least-privilege roles."

---

## Map: every folder is one AI skill from the job descriptions

| Folder / file | AI concept | What to say you can do |
| --- | --- | --- |
| `src/chairside/mcp_server/` | **MCP** (tools, resources, prompts) | Build and secure MCP servers that any AI client can use |
| `src/chairside/knowledge/` | **RAG**: chunking, BM25, Azure AI Search hybrid, embeddings | Ground answers in company data, with citations |
| `src/chairside/agent/azure_openai_agent.py` | **Agent loop**, function calling, Azure OpenAI | Explain and build an agent without a framework |
| `src/chairside/agent/claude_agent.py` | **Agent framework** (Claude Agent SDK) | Compare frameworks; least-privilege tool lists |
| `src/chairside/agent/prompts/system.md` | **Prompt engineering** | Write and version system prompts like code |
| `.claude/skills/`, `.claude/agents/` | **Skills** and sub-agents | Package repeatable AI workflows as Markdown |
| `src/chairside/guardrails.py`, `briefs.py` | **Responsible AI**, structured output, HIPAA mindset | Enforce rules in code, not just in prompts |
| `evals/` | **Evaluations** | Measure AI quality and fail the build when it drops |
| `tests/` | Testing (including a fake LLM) | Test AI code without paying for model calls |
| `src/chairside/observability.py` | **Observability** (App Insights, OpenTelemetry) | Trace every tool call: what, how long, outcome |
| `infra/main.bicep` | **Infrastructure as code**, managed identity, RBAC | Stand up the whole Azure stack repeatably, with no keys |
| `.github/workflows/` | **CI/CD**, OIDC, approval gates | Ship AI safely: tests + evals before deploy |
| `Dockerfile` | Containers | Package and run anywhere (Azure Container Apps) |
| `copilot-studio/` | **Copilot Studio / Power Platform** | Put the MCP tools inside a low-code agent in Teams |
| `dataverse/` | **Dataverse** | Store briefs and feedback with security roles and audit |
| `docs/` | Architecture, governance, runbook, interview guide | Explain the system end to end |

More detail: [docs/learning-path.md](docs/learning-path.md) maps each job description to these files.

---

## Run it on your Mac (about 10 minutes)

You need Python 3.11 or newer. Check with `python3 --version`. If it's older, install a newer one:

```bash
brew install python@3.12
# Installs Python 3.12 with Homebrew (the Mac package manager). Skip if python3 --version shows 3.11+.
```

Get the code and install it:

```bash
mkdir -p ~/code
# Makes a folder called "code" in your home folder (does nothing if it already exists).

cd ~/code
# Moves into that folder.

git clone https://github.com/danmoussa/Dental_AI_Assitant.git
# Downloads this repo into ~/code/Dental_AI_Assitant.

cd Dental_AI_Assitant
# Moves into the project.

python3.12 -m venv .venv
# Creates a private Python install for this project in a hidden .venv folder.

source .venv/bin/activate
# Turns it on for this terminal window. You'll see (.venv) at the start of the prompt.

pip install -e ".[dev]"
# Installs ChairSide and its test tools. -e means "editable": your code changes apply immediately.
```

Check that everything works:

```bash
pytest
# Runs the 30 automated tests. Expect "30 passed".

python evals/run_evals.py --verbose
# Runs the quality checks: does search find the right protocol? Expect "EVALS PASSED".
```

---

## Talk to the MCP server

**Option 1: test it with the MCP Inspector (a web page for poking at MCP servers)**

```bash
python -m chairside.mcp_server --http --port 8080
# Starts the server as a web service at http://localhost:8080/mcp. Leave this terminal open.
```

In a second terminal:

```bash
npx @modelcontextprotocol/inspector
# Opens the Inspector in your browser (answer "y" if it asks to install).
```

In the Inspector: **Transport type** = Streamable HTTP, **URL** = `http://localhost:8080/mcp`, click **Connect**, open **Tools**, pick `search_guidelines`, type `when do we reorder gloves`, click **Run Tool**.

**Option 2: Claude Code** — open this folder and run `claude`. The `.mcp.json` file already connects the ChairSide server; type `/mcp` to see it.

**Option 3: VS Code Copilot** — open this folder in VS Code. `.vscode/mcp.json` lists the server; click **Start** above it, then use Copilot Chat in Agent mode.

**Option 4: Claude Desktop** — open **Claude → Settings → Developer → Edit Config** and add (this path assumes the M3 MacBook Pro and the `~/code` folder above):

```json
{
  "mcpServers": {
    "chairside": {
      "command": "/Users/danielmoussa/code/Dental_AI_Assitant/.venv/bin/python",
      "args": ["-m", "chairside.mcp_server"]
    }
  }
}
```

On the MacBook Air, the path starts with `/Users/highrisehillbilly/` instead. Restart Claude Desktop afterwards.

---

## The MCP server at a glance

| Type | Name | What it does |
| --- | --- | --- |
| Tool | `search_guidelines` | RAG search over the protocols; returns passages + source file (read-only) |
| Tool | `check_request` | Removes names/phones/emails/DOB; flags diagnosis requests |
| Tool | `create_dentist_brief` | Builds the validated 3-line brief (max 50 words, chart number only) |
| Tool | `send_brief_to_dentist` | Sends to Teams **only with `confirm=true`** (human in the loop) |
| Tool | `log_feedback` | Saves thumbs up/down (identifiers removed) |
| Resource | `guideline://index`, `guideline://{name}` | The protocol list and full documents |
| Resource | `chairside://policy` | The rules ChairSide follows |
| Prompt | `answer_from_guidelines`, `dentist_brief` | Reusable starting prompts |
| Web | `/health` | For Azure's health checks (MCP itself is at `/mcp`) |

---

## Where it runs in Azure

See [docs/deploy.md](docs/deploy.md). In short: `infra/main.bicep` creates the registry, Container Apps, Azure AI Search, Azure OpenAI, Key Vault and Application Insights with managed identities. `.github/workflows/deploy.yml` builds and deploys on every push to `main` once the Azure IDs are set as repo secrets.

## What's done and what's next

Done: MCP server (stdio + HTTP), local RAG, Azure AI Search ingest + hybrid search code, guardrails, brief model, two agents, skills, tests, evals, Docker, CI, deploy workflow, Bicep.

Next (good learning steps, in order):
1. Deploy to Azure and switch `CHAIRSIDE_KNOWLEDGE_BACKEND` to `azure` after running `python -m chairside.knowledge.ingest`.
2. Add Entra ID sign-in in front of `/mcp` (docs/deploy.md, step 5).
3. Connect the MCP server to a Copilot Studio agent in Teams ([copilot-studio/README.md](copilot-studio/README.md)).
4. Save briefs and feedback to Dataverse instead of a local file ([dataverse/README.md](dataverse/README.md)).
5. Add LLM-graded evals (groundedness) with Azure AI Foundry evaluators.
