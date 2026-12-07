"""ChairSide: an AI assistant for dental assistants and dentists.

Package map (each folder is one AI concept you can talk about in an interview):

- knowledge/   RAG: split documents into chunks, search them, (optionally) Azure AI Search
- guardrails   Responsible AI: strip patient identifiers, block diagnosis requests
- briefs       Structured output: the 3-line "dentist brief" as a validated model
- mcp_server/  MCP: exposes the tools above to any AI client (Claude, Copilot Studio, VS Code)
- agent/       Agents: an LLM in a loop that picks MCP tools (Azure OpenAI and Claude versions)
- observability Logs and traces (Application Insights when configured)
"""

__version__ = "0.1.0"
