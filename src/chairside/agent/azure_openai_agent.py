"""The agent loop, written out by hand, using Azure OpenAI + the ChairSide MCP server.

This is the "what is an agent?" answer in code:

    messages = [system prompt, user question]
    loop:
        ask the LLM, giving it the list of MCP tools
        if it asks to call a tool  -> call it through MCP, add the result, loop again
        else                       -> that's the final answer

Run it (needs Azure OpenAI; see .env.example):
    pip install -e ".[azure]"
    az login
    python -m chairside.agent.azure_openai_agent "What's our protocol for a failed spore test?"

By default the agent starts the MCP server in-process. Set CHAIRSIDE_MCP_URL to use a remote
one instead, e.g. http://localhost:8080/mcp or your Azure Container Apps URL.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
from typing import Any

from mcp import Client

from chairside.agent import SYSTEM_PROMPT
from chairside.config import get_settings
from chairside.guardrails import DIAGNOSIS_REFUSAL, asks_for_diagnosis
from chairside.observability import track

MAX_STEPS = 6  # safety limit: the agent may call tools at most this many times per question


def mcp_tools_to_openai(tools: list[Any]) -> list[dict[str, Any]]:
    """Translate MCP tool definitions into the OpenAI "function calling" format.

    MCP and OpenAI both describe tools with a name, a description and a JSON Schema for
    the inputs, so the translation is one-to-one.
    """
    return [
        {
            "type": "function",
            "function": {
                "name": t.name,
                "description": t.description or "",
                "parameters": t.input_schema,
            },
        }
        for t in tools
    ]


def tool_result_text(result: Any) -> str:
    """Flatten an MCP tool result into text the LLM can read."""
    if result.structured_content is not None:
        text = json.dumps(result.structured_content)
    else:
        text = "\n".join(getattr(c, "text", "") for c in result.content)
    return f"ERROR: {text}" if result.is_error else text


def _openai_client():
    from azure.identity import DefaultAzureCredential, get_bearer_token_provider
    from openai import AzureOpenAI

    settings = get_settings()
    if not settings.openai_endpoint:
        raise SystemExit("Set AZURE_OPENAI_ENDPOINT first (see .env.example).")
    token = get_bearer_token_provider(DefaultAzureCredential(), "https://cognitiveservices.azure.com/.default")
    return AzureOpenAI(
        azure_endpoint=settings.openai_endpoint,
        azure_ad_token_provider=token,  # Entra ID sign-in: no API key in code
        api_version=settings.openai_api_version,
    )


def _mcp_target():
    url = os.environ.get("CHAIRSIDE_MCP_URL", "").strip()
    if url:
        return url
    from chairside.mcp_server import build_server

    return build_server()


async def ask(question: str, llm=None) -> str:
    """Answer one question. `llm` can be injected (tests use a fake)."""
    # Guardrail BEFORE the model: refuse diagnosis requests without spending tokens.
    if asks_for_diagnosis(question):
        return DIAGNOSIS_REFUSAL

    llm = llm or _openai_client()
    deployment = get_settings().chat_deployment
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": question},
    ]

    async with Client(_mcp_target()) as mcp:
        tools = mcp_tools_to_openai((await mcp.list_tools()).tools)

        for step in range(MAX_STEPS):
            with track("agent.llm_call", step=step) as t:
                response = llm.chat.completions.create(
                    model=deployment, messages=messages, tools=tools, temperature=0.2
                )
                usage = getattr(response, "usage", None)
                if usage is not None:
                    t["prompt_tokens"] = usage.prompt_tokens
                    t["completion_tokens"] = usage.completion_tokens
            message = response.choices[0].message

            if not message.tool_calls:
                return message.content or ""

            # The model asked for one or more tools: run them through MCP.
            messages.append({
                "role": "assistant",
                "content": message.content,
                "tool_calls": [
                    {"id": c.id, "type": "function",
                     "function": {"name": c.function.name, "arguments": c.function.arguments}}
                    for c in message.tool_calls
                ],
            })
            for call in message.tool_calls:
                args = json.loads(call.function.arguments or "{}")
                with track("agent.tool_call", tool=call.function.name):
                    result = await mcp.call_tool(call.function.name, args)
                messages.append({"role": "tool", "tool_call_id": call.id, "content": tool_result_text(result)})

    return "I couldn't finish within the step limit. Please ask the dentist or office manager."


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Ask ChairSide a question (Azure OpenAI agent).")
    parser.add_argument("question")
    args = parser.parse_args(argv)
    print(asyncio.run(ask(args.question)))


if __name__ == "__main__":
    main()
