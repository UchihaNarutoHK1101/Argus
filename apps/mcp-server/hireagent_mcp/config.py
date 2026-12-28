"""MCP server settings, read from env / .env."""

from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    mcp_host: str = "0.0.0.0"
    mcp_port: int = 8100
    mcp_backend: Literal["mock", "google"] = "mock"
    database_url: str = "postgresql+psycopg://hireagent:hireagent@localhost:5432/hireagent"
    # Bearer token clients must send. Empty disables auth (local dev only; logged as a warning).
    mcp_auth_token: str = ""
    mcp_public_url: str = "http://localhost:8100"
    # google backend: token file written by `python -m hireagent_mcp.google_login`.
    google_credentials_json: str = ""
    # Who drafts and calendar events are addressed to: one test address that replaces every
    # candidate's, or "candidate" for the real ones. Sample CVs hold made-up addresses that may
    # belong to someone, so the google backend does not start while this is empty.
    google_recipient: str = ""
    google_calendar_id: str = "primary"
    timezone: str = "Asia/Ho_Chi_Minh"


settings = Settings()
