import asyncio
import logging
from datetime import date, timedelta

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from langchain_ollama import ChatOllama
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from psycopg_pool import AsyncConnectionPool

from .agent.graph import DailySummaryAgent
from .config import settings
from .services.email import EmailService
from .services.instapaper_mcp import InstapaperMCPService
from .services.youtube import YouTubeService

# Configure Logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def run_daily_agent(checkpointer=None):
    logger.info("Starting Daily Agent Job...")

    # 1. Instantiate Services
    instapaper_mcp = InstapaperMCPService()
    youtube = YouTubeService()
    email = EmailService()

    # 2. Instantiate LLM
    llm = ChatOllama(base_url=settings.ollama_base_url, model=settings.ollama_model)

    # 3. Create Agent with MCP Service
    agent = DailySummaryAgent(
        instapaper_mcp_service=instapaper_mcp,
        transcript_service=youtube,
        notification_service=email,
        llm=llm,
        checkpointer=checkpointer
    )

    # 4. Define target date (Yesterday)
    yesterday = date.today() - timedelta(days=1)

    # 5. Run Graph
    # We use a thread_id config for checkpointing persistence
    config = {"configurable": {"thread_id": "daily_summary_1"}}

    try:
        inputs = {"target_date": yesterday}
        # invoke is sync or async? langgraph.CompiledGraph is usually invoked synchronously
        # but if using async checkpointer it might need ainvoke.
        # Let's use ainvoke for safety with async tools if any (though ours are sync mostly)
        # But wait, our services are sync (requests).
        # We should use `invoke`.
        # However, PostgresSaver is likely async.
        # If checkpointer is async, we MUST use ainvoke.

        # Since the agent graph is async, we must use ainvoke.
        await agent.graph.ainvoke(inputs, config=config)

        logger.info("Daily Agent Job Completed.")

    except Exception as e:
        logger.error(f"Job failed: {e}")


async def main():
    logger.info("Initializing Agent System...")

    # Setup Postgres Checkpointer
    # Format: "postgresql://user:password@host:port/dbname"
    conn_string = f"postgresql://{settings.postgres_user}:{settings.postgres_password}@{settings.postgres_host}:{settings.postgres_port}/{settings.postgres_db}"

    async with AsyncConnectionPool(conn_string, min_size=1, max_size=10, kwargs={"autocommit": True}) as pool:
        checkpointer = AsyncPostgresSaver(pool)

        # Ensure tables exist (setup)
        await checkpointer.setup()

        # Scheduler
        scheduler = AsyncIOScheduler()

        # Schedule job to run daily at 7:00 AM
        scheduler.add_job(run_daily_agent, "cron", hour=7, minute=0, args=[checkpointer])

        # Also run immediately for verification (optional, can be flagged)
        logger.info("Running immediate start for verification...")
        await run_daily_agent(checkpointer)

        scheduler.start()
        logger.info("Scheduler started. Waiting for next job...")

        # Keep alive
        try:
            while True:
                await asyncio.sleep(1)
        except (KeyboardInterrupt, SystemExit):
            pass


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
