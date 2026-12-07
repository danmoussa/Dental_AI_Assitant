"""Agents: an LLM in a loop that decides which MCP tool to call next.

Two versions of the same agent, so you can compare frameworks in an interview:
- azure_openai_agent.py  the loop written by hand (Azure OpenAI function calling + MCP client)
- claude_agent.py        the Claude Agent SDK, which runs the loop for you

Both use the SAME MCP server and the SAME system prompt (prompts/system.md).
"""

from pathlib import Path

SYSTEM_PROMPT = (Path(__file__).parent / "prompts" / "system.md").read_text(encoding="utf-8")
