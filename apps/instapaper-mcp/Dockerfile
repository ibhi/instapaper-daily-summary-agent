FROM python:3.12-slim

WORKDIR /app

# Install uv
RUN pip install uv

# Copy project files
COPY pyproject.toml .
COPY README.md .


# Install the project
RUN uv pip install --system -e ".[dev]"

COPY src/ src/

# Environment variables
ENV INSTAPAPER_CONSUMER_KEY=""
ENV INSTAPAPER_CONSUMER_SECRET=""
ENV INSTAPAPER_USERNAME=""
ENV INSTAPAPER_PASSWORD=""
ENV ALLOWED_HOSTS="*"


# Run the server
# FastMCP runs on 0.0.0.0 by default? Or stdio?
# We need to run it as SSE server if we want docker networking?
# FastMCP has `run_sse`? Or just `run`?
# `mcp.run()` in `server.py` usually does stdio?
# The user wants "FastMCP" which has `fastmcp run` CLI but `mcp.run()` inside script.
# FastMCP documentation says it supports SSE.
# If I use `mcp.run()`, it likely defaults to stdio unless arguments provided.
# But I want to expose it as HTTP SSE server.
# `fastmcp run instapaper_mcp.server:mcp --transport sse --port 3000`?
# Or `mcp.run(transport='sse')`?
# In `server.py`, I have `mcp.run()`.
# Let's check `server.py` again.
# I used `FastMCP("instapaper-mcp")`.
# `mcp.run()` invokes the CLI entrypoint logic?
# I will use `fastmcp run` command in Dockerfile.
# OR `uv run fastmcp run instapaper_mcp.server:mcp --transport sse --port 3000 --host 0.0.0.0`

CMD ["fastmcp", "run", "src/instapaper_mcp/server.py", "--transport", "sse", "--port", "3000", "--host", "0.0.0.0"]
