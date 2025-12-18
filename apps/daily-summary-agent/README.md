# Daily Summary Agent

The orchestration core of the daily digest system. This app uses [LangGraph](https://github.com/langchain-ai/langgraph) to execute a deterministic workflow that transforms your reading list into a concise summary.

## Features

- **Deterministic Flow**: Uses a structured graph to ensure reliable fetching, processing, and summarization.
- **YouTube Integration**: Automatically detects YouTube links and fetches transcripts for high-quality video summaries.
- **Persistence**: Integrates with Postgres to track state and ensure jobs are not duplicated.
- **Scheduling**: Includes a built-in scheduler to run summaries at your preferred time.
- **MCP Native**: Communicates with the Instapaper MCP server using standardized protocols.

## Workflow

The agent follows these steps:
1. **`fetch_bookmarks`**: Retrieves bookmarks filtered by the target date via the Instapaper MCP.
2. **`process_content`**: Fetches full article text and YouTube transcripts.
3. **`summarize`**: Uses the local Ollama LLM to group articles by theme and generate summaries.
4. **`finalize`**: Formats the summary into a clean HTML email.
5. **`send_email`**: Delivers the digest via SMTP.

## Configuration

The agent is configured via environment variables or a `.env` file:

| Variable | Description | Default |
|----------|-------------|---------|
| `DATABASE_URL` | Postgres connection string | - |
| `OLLAMA_BASE_URL` | URL for your local Ollama instance | `http://localhost:11434` |
| `OLLAMA_MODEL` | The model to use for summarization | `llama3` |
| `SMTP_SERVER` | SMTP host for sending emails | - |
| `SMTP_PORT` | SMTP port | `587` |
| `EMAIL_FROM` | Sender address | - |
| `EMAIL_TO` | Recipient address | - |

## Installation & Usage

```bash
# Install dependencies
uv sync

# Run the agent
uv run daily-summary-agent
```

## Testing

The project includes a suite of unit and integration tests:

```bash
# Run all tests
uv run pytest

# Run a specific debug flow (requires DB and MCP)
uv run pytest tests/test_integration_debug.py
```
