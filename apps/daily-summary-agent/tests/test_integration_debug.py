import pytest
import asyncio
from datetime import date, timedelta
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from psycopg_pool import AsyncConnectionPool
from langchain_ollama import ChatOllama

from daily_summary_agent.config import settings
from daily_summary_agent.services.instapaper import InstapaperService
from daily_summary_agent.services.youtube import YouTubeService
from daily_summary_agent.services.email import EmailService
from daily_summary_agent.agent.graph import DailySummaryAgent

# Use a marker so this doesn't run with standard unit tests if desired
@pytest.mark.integration
@pytest.mark.asyncio
async def test_debug_run_full_flow():
    """
    Runs the agent using the ACTUAL setup (credentials from .env, local DB).
    This is for manual debugging.
    """
    print("\n--- Starting Debug Run ---")
    
    # 1. Instantiate Services with Real Implementations
    instapaper = InstapaperService()
    youtube = YouTubeService()
    
    # Use Dummy Email Service for debugging to avoid sending real emails
    class DummyEmailService:
        async def send_daily_summary(self, subject, body):
            print("="*50)
            print(f"DUMMY EMAIL SERVICE - SENDING EMAIL")
            print(f"Subject: {subject}")
            print(f"Body Length: {len(body)}")
            print("="*50)
            
    email = DummyEmailService()
    
    # 2. Instantiate LLM
    llm = ChatOllama(base_url=settings.ollama_base_url, model=settings.ollama_model)
    
    # 3. Setup Checkpointer (Connecting to localhost:5432, assuming docker is up)
    # Note: Test runs on HOST, so we use localhost, not 'db'.
    # settings.postgres_host likely defaults to 'localhost' if not overridden.
    # If .env sets it to 'db', we might need to override it here for the test.
    
    # We'll try using the settings as-is first, but if it fails, override.
    # Usually locally we want .env to be good for Docker.
    # Docker uses POSTGRES_HOST=db. 
    # If User .env has POSTGRES_HOST=db, it won't work on host.
    # Let's override purely for this test.
    test_db_host = "localhost" 
    conn_string = f"postgresql://{settings.postgres_user}:{settings.postgres_password}@{test_db_host}:{settings.postgres_port}/{settings.postgres_db}"
    
    print(f"Connecting to DB at: {conn_string}")
    
    try:
        async with AsyncConnectionPool(conn_string, min_size=1, max_size=10, kwargs={"autocommit": True}) as pool:
            checkpointer = AsyncPostgresSaver(pool)
            
            # Setup tables if needed
            await checkpointer.setup()
            
            # 4. Create Agent
            agent = DailySummaryAgent(instapaper, youtube, email, llm, checkpointer)
            
            # 5. Define Inputs (Yesterday)
            target_date = date.today() - timedelta(days=1)
            # OR specific date if debugging:
            # target_date = date(2023, 12, 16) 
            
            print(f"Target Date: {target_date}")
            
            config = {"configurable": {"thread_id": "debug_run_1"}}
            
            # 6. Run
            inputs = {"target_date": target_date}
            
            # We use invoke/ainvoke
            print("Invoking Agent...")
            result = await agent.graph.ainvoke(inputs, config=config)
            
            # 7. Print Results
            print("\n--- Debug Run Complete ---")
            print(f"Subject: {result.get('email_subject')}")
            print(f"Body Length: {len(result.get('email_body', ''))}")
            # print(result.get('email_body')) # Uncomment to see full HTML
            
            assert "email_body" in result
            
    except Exception as e:
        print(f"\n[!] Debug Run Failed: {e}")
        # Identify connection errors
        if "Connection refused" in str(e):
             pytest.fail(f"Could not connect to Postgres at {test_db_host}. Ensure Docker is running (docker compose up -d).")
        raise
