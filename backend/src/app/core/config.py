from functools import lru_cache
from typing import Any

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    environment: str = "local"
    debug: bool = False
    project_name: str = "ideologicalatlas"

    aws_region: str = "eu-west-3"
    aws_endpoint_url: str | None = None
    table_name: str = "ideological_atlas"
    ssm_parameter_prefix: str | None = None
    ssm_load_on_startup: bool = False

    media_bucket: str = ""
    media_base_url: str = "http://localhost:9010"
    # Private bucket with the precomputed catalogue. It holds drafts, so it must never
    # be the media bucket, which is public. Empty disables the snapshot.
    catalogue_bucket: str = ""

    jwt_secret: str = "change-me"
    jwt_algorithm: str = "HS256"
    access_token_lifetime: int = 86400
    refresh_token_lifetime: int = 604800

    google_client_id: str = ""

    ses_from_email: str = "noreply@ideologicalatlas.com"
    ses_from_name: str = "Ideological Atlas"
    ses_configuration_set: str | None = None
    ses_use_local_smtp: bool = False
    local_smtp_host: str = "localhost"
    local_smtp_port: int = 1025

    base_site_url: str = "http://localhost:3000"
    cors_allowed_origins: str = "http://localhost:3000,http://localhost:3031"
    password_min_length: int = 7

    lockout_max_attempts: int = 5
    # Second limit per account whatever the source address. It is higher so that a
    # third party cannot block somebody else's account with a handful of requests.
    lockout_max_attempts_per_account: int = 25
    lockout_window_seconds: int = 1800
    reset_token_ttl_seconds: int = 1800
    anonymous_answer_ttl_days: int = 365

    superuser_email: str | None = None
    superuser_username: str = "admin"
    superuser_password: str | None = None

    @property
    def is_production(self) -> bool:
        return self.environment == "prod" and not self.debug

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_allowed_origins.split(",") if origin.strip()]

    def load_ssm_parameters(self) -> None:
        if not self.ssm_parameter_prefix or not self.ssm_load_on_startup:
            return

        import boto3

        client = boto3.client("ssm", region_name=self.aws_region)
        paginator = client.get_paginator("get_parameters_by_path")

        values: dict[str, Any] = {}
        for page in paginator.paginate(
            Path=self.ssm_parameter_prefix, WithDecryption=True, Recursive=False
        ):
            for parameter in page["Parameters"]:
                key = parameter["Name"].rsplit("/", 1)[-1].lower()
                values.setdefault(key, parameter["Value"])

        for field in type(self).model_fields:
            if values.get(field):
                setattr(self, field, values[field])


@lru_cache
def get_settings() -> Settings:
    instance = Settings()
    instance.load_ssm_parameters()
    return instance


settings = get_settings()
