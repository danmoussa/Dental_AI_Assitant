# ChairSide: notes for Claude Code

ChairSide is a learning project: a dental-office AI assistant built around an MCP server.
The owner is learning AI for interviews, so keep code simple, commented, and explain changes plainly.

## Layout
- `src/chairside/mcp_server/` the MCP server (MCP Python SDK v2: `MCPServer`, not `FastMCP`)
- `src/chairside/knowledge/` RAG: chunking, local BM25 store, Azure AI Search store, ingest
- `src/chairside/guardrails.py`, `briefs.py` Responsible AI rules and the dentist brief model
- `src/chairside/agent/` agents (Azure OpenAI hand-written loop; Claude Agent SDK)
- `data/guidelines/` SAMPLE protocols for a fictional office (not clinical guidance)
- `evals/` retrieval evals; `tests/` pytest; `infra/` Bicep; `.github/workflows/` CI/CD

## Commands
- Install: `python3 -m venv .venv && source .venv/bin/activate && pip install -e ".[dev]"`
- Tests: `pytest`
- Evals: `python evals/run_evals.py`
- MCP server (stdio): `python -m chairside.mcp_server`; HTTP: `python -m chairside.mcp_server --http --port 8080`
- Inspector: run the HTTP server, then `npx @modelcontextprotocol/inspector` and connect to `http://localhost:8080/mcp` (Streamable HTTP)

## Rules
- Never add real patient data. Sample data stays fictional.
- Tools must not diagnose or recommend treatment; keep the guardrails and the confirm step on sending.
- Every new MCP tool needs: a docstring the model can read, annotations, a test in `tests/test_mcp_server.py`.
- Every new protocol document needs at least one question in `evals/questions.jsonl`.
- Terminal commands in docs: complete and copy-pasteable, with each line explained.
