import typing as t

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="APP_")

    listen_ip: str = "0.0.0.0"  # noqa: S104
    listen_port: int = 80
    yagsvc_url: str
    # "json" for deployed environments, "text" (human-readable, colored on a TTY) for local development
    log_format: t.Literal["json", "text"] = "json"


settings = Settings()  # pyright: ignore[reportCallIssue]  # values come from env
