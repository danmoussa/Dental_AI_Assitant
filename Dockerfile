# ChairSide MCP server container. Each line explained, because this is a learning repo.

# Start from a small official Linux image that already has Python.
FROM python:3.12-slim

# Don't write .pyc files; print logs immediately (so Azure log stream shows them live).
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOST=0.0.0.0 \
    PORT=8080 \
    CHAIRSIDE_GUIDELINES_DIR=/app/data/guidelines \
    CHAIRSIDE_FEEDBACK_FILE=/tmp/chairside/feedback.jsonl

# Work inside /app in the container.
WORKDIR /app

# Copy the project definition and code, then install it with the Azure extras.
COPY pyproject.toml README.md ./
COPY src ./src
COPY data ./data
RUN pip install --no-cache-dir ".[azure]"

# Run as a normal user, not root (a basic container security rule).
RUN useradd --create-home --uid 10001 chairside
USER chairside

# Document the port; Azure Container Apps' "target port" must match it.
EXPOSE 8080

# Start the MCP server in web (streamable HTTP) mode. MCP endpoint: /mcp, health: /health
CMD ["python", "-m", "chairside.mcp_server", "--http"]
