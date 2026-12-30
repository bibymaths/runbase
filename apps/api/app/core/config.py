from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Application
    app_name: str = "AlgoCell API"
    debug: bool = False

    # Database
    database_url: str = "postgresql+psycopg://algocell:algocell@localhost:5432/algocell"

    # Storage
    artifact_storage_root: str = "storage_data"

    # Job execution
    max_job_timeout: int = 86400  # 24 h
    default_job_timeout: int = 3600  # 1 h
    runner_type: str = "local"  # local | batch | slurm
    max_retries: int = 3
    batch_size: int = 10

    # Seashells live-streaming
    seashells_enabled: bool = False
    seashells_url: str = "https://seashells.io"

    # CORS
    cors_origins: list[str] = ["http://localhost:3000"]


settings = Settings()
