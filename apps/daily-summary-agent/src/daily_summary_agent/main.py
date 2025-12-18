import asyncio
import logging
import sys
from datetime import date, timedelta

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from langchain_ollama import ChatOllama
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from psycopg_pool import AsyncConnectionPool

from daily_summary_agent.agent.graph import DailySummaryAgent
from daily_summary_agent.config import settings
from daily_summary_agent.services.email import EmailService
from daily_summary_agent.services.youtube import YouTubeService

# Configure Logging to stdout
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    stream=sys.stdout
)
logger = logging.getLogger(__name__)


async def run_daily_agent(checkpointer=None):
    logger.info("--- ENTERING run_daily_agent ---")

    try:
        # 1. Instantiate Services
        logger.info("Instantiating Services...")
        youtube = YouTubeService()
        email = EmailService()

        # 2. Instantiate LLM
        logger.info(f"Instantiating LLM with model: {settings.ollama_model} at {settings.ollama_base_url}")
        llm = ChatOllama(base_url=settings.ollama_base_url, model=settings.ollama_model)

        # 3. Create Agent
        logger.info("Creating DailySummaryAgent instance...")
        agent = DailySummaryAgent(
            mcp_server_url="http://instapaper-mcp:3000/sse",
            transcript_service=youtube,
            notification_service=email,
            llm=llm,
            checkpointer=checkpointer
        )

        # 4. Define target date (Yesterday)
        yesterday = date.today() - timedelta(days=1)
        logger.info(f"Target date set to: {yesterday}")

        # 5. Run Agent
        config = {"configurable": {"thread_id": "daily_summary_v4"}}
        logger.info(f"Invoking agent.run for {yesterday} with thread_id: daily_summary_v4")
        
        result = await agent.run(target_date=yesterday, config=config)
        
        logger.info(f"Agent run completed. Result keys: {list(result.keys()) if result else 'None'}")
        if result and "messages" in result:
            for i, msg in enumerate(result["messages"]):
                logger.info(f"Result message {i}: {msg.content}")

    except Exception as e:
        logger.error(f"FATAL ERROR in run_daily_agent: {e}", exc_info=True)
    finally:
        logger.info("--- EXITING run_daily_agent ---")


async def main():
    logger.info("Starting main initialization...")

    try:
        # Setup Postgres Checkpointer
        conn_string = f"postgresql://{settings.postgres_user}:{settings.postgres_password}@{settings.postgres_host}:{settings.postgres_port}/{settings.postgres_db}"
        logger.info(f"Connecting to Postgres for checkpointer...")

        async with AsyncConnectionPool(conn_string, min_size=1, max_size=10, kwargs={"autocommit": True}) as pool:
            logger.info("Connection pool established.")
            checkpointer = AsyncPostgresSaver(pool)

            # Ensure tables exist
            logger.info("Setting up checkpointer tables...")
            await checkpointer.setup()

            # Run immediately for verification
            logger.info("TRIGGERING IMMEDIATE AGENT RUN...")
            await run_daily_agent(checkpointer)
            logger.info("IMMEDIATE AGENT RUN FINISHED.")

            # Scheduler
            logger.info("Initializing Scheduler...")
            scheduler = AsyncIOScheduler()
            scheduler.add_job(run_daily_agent, "cron", hour=7, minute=0, args=[checkpointer])
            scheduler.start()
            logger.info("Scheduler started.")

            # Keep alive
            logger.info("Entering keep-alive loop...")
            while True:
                await asyncio.sleep(1)
                
    except Exception as e:
        logger.error(f"CRITICAL ERROR in main: {e}", exc_info=True)


if __name__ == "__main__":
    logger.info("Script manually started via __name__ == '__main__'")
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("KeyboardInterrupt received, exiting.")
