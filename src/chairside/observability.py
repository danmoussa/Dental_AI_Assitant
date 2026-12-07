"""Observability: know what the AI did, how long it took, and what it cost.

- Always: structured (JSON) logs to stdout. Container Apps sends stdout to Log Analytics.
- If APPLICATIONINSIGHTS_CONNECTION_STRING is set and the [azure] extras are installed:
  OpenTelemetry traces go to Application Insights too.

Interview point: "every tool call is logged with its name, duration and outcome, so I can
answer 'what did the AI do and why' after the fact."
"""

from __future__ import annotations

import json
import logging
import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager

from chairside.config import get_settings

_configured = False
log = logging.getLogger("chairside")


class _JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {"level": record.levelname, "logger": record.name, "msg": record.getMessage()}
        payload.update(getattr(record, "fields", {}))
        return json.dumps(payload)


def setup_logging() -> None:
    """Configure logging once. Logs go to stderr so stdio MCP traffic on stdout stays clean."""
    global _configured
    if _configured:
        return
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(_JsonFormatter())
    log.addHandler(handler)
    log.setLevel(logging.INFO)
    log.propagate = False

    conn = get_settings().appinsights_connection_string
    if conn:
        try:
            from azure.monitor.opentelemetry import configure_azure_monitor

            configure_azure_monitor(connection_string=conn, logger_name="chairside")
            log.info("Application Insights enabled")
        except ImportError:
            log.warning("APPLICATIONINSIGHTS_CONNECTION_STRING set but [azure] extras not installed")
    _configured = True


@contextmanager
def track(event: str, **fields: object) -> Iterator[dict[str, object]]:
    """Time a block and log it: `with track("tool.search", query=q) as t: ... t["hits"] = 3`."""
    setup_logging()
    extra: dict[str, object] = dict(fields)
    start = time.perf_counter()
    try:
        yield extra
        extra["outcome"] = "ok"
    except Exception as exc:
        extra["outcome"] = "error"
        extra["error"] = type(exc).__name__
        raise
    finally:
        extra["duration_ms"] = round((time.perf_counter() - start) * 1000, 1)
        log.info(event, extra={"fields": {"event": event, **extra}})
