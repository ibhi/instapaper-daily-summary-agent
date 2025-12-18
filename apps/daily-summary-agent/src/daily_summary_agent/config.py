from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Instapaper
    # instapaper_consumer_key: str
    # instapaper_consumer_secret: str
    # instapaper_username: str
    # instapaper_password: str

    # Email
    smtp_server: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_username: str
    smtp_password: str
    email_from: str
    email_to: str

    # Ollama
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.2"

    # Postgres
    postgres_db: str = "agent_db"
    postgres_user: str = "postgres"
    postgres_password: str = "postgres"
    postgres_host: str = "localhost"
    postgres_port: int = 5432

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


settings = Settings()
