"""All settings in one place. They come from the environment, and never from the code."""

from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

NOTHING = SecretStr("")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    db_host: str = "127.0.0.1"
    db_port: int = 5487
    db_name: str = "helphub"
    owner_password: SecretStr = NOTHING  # only for migrations and backups
    tickets_password: SecretStr = NOTHING
    manual_password: SecretStr = NOTHING
    refunds_password: SecretStr = NOTHING
    worker_password: SecretStr = NOTHING
    door_password: SecretStr = NOTHING

    # Two people may sign passes. Each has a private key. The counters only know the public ones.
    desk_private: SecretStr = NOTHING
    door_private: SecretStr = NOTHING
    desk_public: str = ""
    door_public: str = ""

    tickets_url: str = "http://127.0.0.1:8092/mcp"
    manual_url: str = "http://127.0.0.1:8093/mcp"
    refunds_url: str = "http://127.0.0.1:8094/mcp"
    listen: str = "127.0.0.1"

    model_host: str = "http://127.0.0.1:11434"
    model: str = "qwen3:4b-instruct"
    model_threads: int = 0  # 0: Ollama decides. Measure it on the machine that will run it
    secret: SecretStr = NOTHING  # signs the login cookies
    secure_cookie: bool = True  # false only for http://127.0.0.1
    traces: str = "traces"
    version: str = "dev"

    def database(self, role: str) -> str:
        """The address for one role: owner, tickets, manual, refunds, worker or door."""
        password = getattr(self, f"{role}_password").get_secret_value()
        user = "postgres" if role == "owner" else role
        return (
            f"host={self.db_host} port={self.db_port} dbname={self.db_name}"
            f" user={user} password={password}"
        )

    def url(self, counter: str) -> str:
        address: str = getattr(self, f"{counter}_url")
        return address


@lru_cache
def settings() -> Settings:
    return Settings()
