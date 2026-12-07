"""The same agent, built with the Claude Agent SDK.

Difference from azure_openai_agent.py: the SDK runs the agent loop for you. You declare the
MCP server, which tools are allowed, the system prompt and a turn limit; it does the rest.

Run it:
    pip install -e ".[claude]"
    export ANTHROPIC_API_KEY=...        (the SDK also needs the Claude Code CLI installed)
    python -m chairside.agent.claude_agent "Which treatments need pre-authorization?"
"""

from __future__ import annotations

import argparse
import asyncio
import sys

from chairside.agent import SYSTEM_PROMPT

# Least privilege: the agent may use only these tools. Tool names from an MCP server are
# written mcp__<server name>__<tool name>.
ALLOWED_TOOLS = [
    "mcp__chairside__search_guidelines",
    "mcp__chairside__check_request",
    "mcp__chairside__create_dentist_brief",
    "mcp__chairside__log_feedback",
    # send_brief_to_dentist is left out on purpose: sending stays a human action in this CLI.
]


async def ask(question: str) -> str:
    from claude_agent_sdk import AssistantMessage, ClaudeAgentOptions, TextBlock, query

    options = ClaudeAgentOptions(
        system_prompt=SYSTEM_PROMPT,
        mcp_servers={
            "chairside": {"type": "stdio", "command": sys.executable, "args": ["-m", "chairside.mcp_server"]},
        },
        allowed_tools=ALLOWED_TOOLS,
        tools=[],          # no built-in tools (no file or shell access): only ChairSide's MCP tools
        max_turns=6,
    )
    parts: list[str] = []
    async for message in query(prompt=question, options=options):
        if isinstance(message, AssistantMessage):
            parts.extend(block.text for block in message.content if isinstance(block, TextBlock))
    return "\n".join(parts).strip()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Ask ChairSide a question (Claude Agent SDK).")
    parser.add_argument("question")
    args = parser.parse_args(argv)
    print(asyncio.run(ask(args.question)))


if __name__ == "__main__":
    main()
