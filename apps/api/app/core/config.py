from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Application
    app_name: str = "BioPlat API"
    debug: bool = False

    # Database
    database_url: str = "postgresql://bioplatform:bioplatform@localhost:5432/bioplatform"

    # Storage
    storage_backend: str = "local"
    storage_local_root: str = "storage_data"

    # CORS
    cors_origins: list[str] = ["http://localhost:3000"]


settings = Settings()
