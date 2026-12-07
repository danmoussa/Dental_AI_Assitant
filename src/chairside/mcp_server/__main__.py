"""Run the ChairSide MCP server.

Local, for Claude Desktop / Claude Code / VS Code (stdio: the app starts this as a program):
    python -m chairside.mcp_server

As a web service, the way Azure Container Apps runs it (streamable HTTP at /mcp):
    python -m chairside.mcp_server --http --port 8080

Environment variables HOST and PORT override the defaults (the Dockerfile sets HOST=0.0.0.0).
"""

from __future__ import annotations

import argparse
import os

from chairside.mcp_server.server import build_server
from chairside.observability import log, setup_logging


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="ChairSide MCP server")
    parser.add_argument("--http", action="store_true", help="Serve streamable HTTP instead of stdio.")
    parser.add_argument("--host", default=os.environ.get("HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", "8080")))
    args = parser.parse_args(argv)

    setup_logging()
    server = build_server()

    if args.http:
        log.info(f"ChairSide MCP server on http://{args.host}:{args.port}/mcp")
        # stateless_http: no per-client session memory, so Azure can run several copies side by side.
        server.run(transport="streamable-http", host=args.host, port=args.port, stateless_http=True)
    else:
        server.run()  # stdio


if __name__ == "__main__":
    main()
