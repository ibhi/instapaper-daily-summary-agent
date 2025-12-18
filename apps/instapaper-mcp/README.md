# Instapaper MCP Server

A Python-based [Model Context Protocol](https://modelcontextprotocol.io/) server for the Instapaper API. It provides a structured interface for AI agents to browse, read, and manage bookmarks.

## Capabilities

### Tools
- `list_bookmarks`: Browse unread, archived, or starred articles.
- `get_article_content`: Fetch the full text of a specific article.
- `get_articles_content_bulk`: Efficiently fetch content for multiple articles.
- `add_bookmark`: Save new URLs to your Instapaper.
- `star`/`archive`/`delete`: Lifecycle management for your bookmarks.
- `move_bookmark`: Organize articles into folders.

### Resources
- Browse your custom folders.
- Access saved highlights and excerpts.

## Configuration

Requires valid Instapaper API credentials (Consumer Key/Secret and XAuth credentials).

| Variable | Description |
|----------|-------------|
| `INSTAPAPER_CONSUMER_KEY` | Your Instapaper OAuth consumer key |
| `INSTAPAPER_CONSUMER_SECRET` | Your Instapaper OAuth consumer secret |
| `INSTAPAPER_USERNAME` | Your Instapaper account email |
| `INSTAPAPER_PASSWORD` | Your Instapaper account password |

## Usage

### Running as a Standalone SSE Server
The server runs over SSE by default, making it suitable for Docker and remote agent connections.

```bash
uv run instapaper-mcp
```

### Integration
Other agents can connect to this server via its SSE endpoint (defaulting to `:3000/sse` in Docker).

## Development

```bash
# Sync dependencies
uv sync

# Run tests
uv run pytest
```
