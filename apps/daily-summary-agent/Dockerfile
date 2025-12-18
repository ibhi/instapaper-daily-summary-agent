FROM python:3.11-slim

WORKDIR /app

# Install uv
RUN pip install uv

# Copy project definition
COPY pyproject.toml .
COPY README.md .

# Copy source
COPY src/ src/

# Install the project
RUN uv pip install --system -e ".[dev]"

CMD ["python", "-m", "daily_summary_agent.main"]
