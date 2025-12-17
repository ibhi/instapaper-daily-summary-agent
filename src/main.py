import asyncio
import logging
from datetime import datetime, timedelta, date
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from langchain_ollama import ChatOllama
from langchain_postgres import PostgresSaver
from psycopg_pool import AsyncConnectionPool

from .config import settings
from .services.instapaper import InstapaperService
from .services.youtube import YouTubeService
from .services.email import EmailService
from .agent.graph import DailySummaryAgent

# Configure Logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def run_daily_agent(checkpointer=None):
    logger.info("Starting Daily Agent Job...")
    
    # 1. Instantiate Services
    instapaper = InstapaperService()
    youtube = YouTubeService()
    email = EmailService()
    
    # 2. Instantiate LLM
    llm = ChatOllama(base_url=settings.ollama_base_url, model=settings.ollama_model)
    
    # 3. Create Agent
    agent = DailySummaryAgent(instapaper, youtube, email, llm, checkpointer)
    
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
        
        if checkpointer:
            await agent.graph.ainvoke(inputs, config=config)
        else:
            agent.graph.invoke(inputs, config=config)
            
        logger.info("Daily Agent Job Completed.")
        
    except Exception as e:
        logger.error(f"Job failed: {e}")

async def main():
    logger.info("Initializing Agent System...")
    
    # Setup Postgres Checkpointer
    # Format: "postgresql://user:password@host:port/dbname"
    conn_string = f"postgresql://{settings.postgres_user}:{settings.postgres_password}@{settings.postgres_host}:{settings.postgres_port}/{settings.postgres_db}"
    
    async with AsyncConnectionPool(conn_string, min_size=1, max_size=10, kwargs={"autocommit": True}) as pool:
        checkpointer = PostgresSaver(pool)
        
        # Ensure tables exist (setup)
        await checkpointer.setup()
        
        # Scheduler
        scheduler = AsyncIOScheduler()
        
        # Schedule job to run daily at 7:00 AM
        scheduler.add_job(run_daily_agent, 'cron', hour=7, minute=0, args=[checkpointer])
        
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
