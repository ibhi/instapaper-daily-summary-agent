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
from .services.youtube import YouTubeService

# Configure Logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def run_daily_agent(checkpointer=None):
    logger.info("Starting Daily Agent Job...")

    # 1. Instantiate Services
    youtube = YouTubeService()
    email = EmailService()

    # 2. Instantiate LLM
    llm = ChatOllama(base_url=settings.ollama_base_url, model=settings.ollama_model)

    # 3. Create ReAct Agent with MCP integration
    agent = DailySummaryAgent(
        mcp_server_url="http://instapaper-mcp:3000/sse",
        transcript_service=youtube,
        notification_service=email,
        llm=llm,
        checkpointer=checkpointer
    )

    # 4. Define target date (Yesterday)
    yesterday = date.today() - timedelta(days=1)

    # 5. Run Agent
    config = {"configurable": {"thread_id": "daily_summary_v3"}}

    try:
        logger.info(f"Running agent for date: {yesterday}")
        result = await agent.run(target_date=yesterday, config=config)
        for message in result["messages"]:
            message.pretty_print()
        logger.info(f"Daily Agent Job Completed. Result keys: {result.keys() if result else 'None'}")

    except Exception as e:
        logger.error(f"Job failed: {e}")
        import traceback
        traceback.print_exc()


async def main():
    logger.info("Initializing Agent System...")

    # Setup Postgres Checkpointer
    conn_string = f"postgresql://{settings.postgres_user}:{settings.postgres_password}@{settings.postgres_host}:{settings.postgres_port}/{settings.postgres_db}"

    async with AsyncConnectionPool(conn_string, min_size=1, max_size=10, kwargs={"autocommit": True}) as pool:
        checkpointer = AsyncPostgresSaver(pool)

        # Ensure tables exist
        await checkpointer.setup()

        # Scheduler
        scheduler = AsyncIOScheduler()

        # Schedule job to run daily at 7:00 AM
        scheduler.add_job(run_daily_agent, "cron", hour=7, minute=0, args=[checkpointer])

        # Run immediately for verification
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
