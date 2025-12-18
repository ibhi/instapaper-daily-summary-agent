# Content Daily Summary Agent

A modular system to curate your daily reading and viewing habits. It fetches your saved content from Instapaper, processes YouTube transcripts, generates intelligent summaries using local LLMs (Ollama), and delivers a beautifully formatted digest to your inbox.

## Project Structure

This project is organized as a [uv](https://github.com/astral-sh/uv) workspace:

- **`apps/daily-summary-agent`**: The core orchestration agent. It uses LangGraph to manage the deterministic workflow of fetching, summarizing, and notifying.
- **`apps/instapaper-mcp`**: A Python-based Model Context Protocol (MCP) server that provides a standardized interface for interacting with the Instapaper API.

## Architecture

The system follows a decoupled architecture using the Model Context Protocol:

```mermaid
graph TD
    subgraph "Local Environment"
        Ollama[Ollama LLM]
        DB[(Postgres DB)]
    end

    subgraph "Daily Summary Agent"
        Agent[LangGraph Agent]
        Scheduler[APScheduler]
    end

    subgraph "Instapaper MCP"
        MCPServer[MCP Server]
        API[Instapaper API]
    end

    Scheduler --> Agent
    Agent --> DB
    Agent --> Ollama
    Agent -- "SSE" --> MCPServer
    MCPServer --> API
    Agent -- "SMTP" --> Email[User Email]
```

## Quick Start

### Prerequisites

- [uv](https://docs.astral.sh/uv/) installed.
- [Docker](https://www.docker.com/) and Docker Compose.
- [Ollama](https://ollama.ai/) running locally with your model of choice (e.g., `llama3`).

### Configuration

1. Copy the example environment file in the agent directory:
   ```bash
   cp apps/daily-summary-agent/.env.example apps/daily-summary-agent/.env
   ```
2. Fill in your credentials in `apps/daily-summary-agent/.env`:
   - Instapaper API credentials.
   - SMTP settings for email delivery.
   - Ollama configuration.
   - Postgres credentials.

### Running with Docker Compose

The easiest way to run the entire stack is via Docker Compose:

```bash
docker compose up -d
```

This will start:
1. The Instapaper MCP server on port 3000.
2. A Postgres database for agent checkpointing.
3. The Daily Summary Agent, which will run immediately for verification and then schedule daily runs at 7:00 AM.

## Development

To run locally for development:

```bash
# Sync all workspace dependencies
uv sync

# Run the MCP server
cd apps/instapaper-mcp
uv run instapaper-mcp

# Run the Agent
cd apps/daily-summary-agent
uv run daily-summary-agent
```

## Deployment

The system is designed to be self-hosted. The Docker Compose setup provides a production-ready environment with persistent storage for checkpoints and a scheduled execution flow.
