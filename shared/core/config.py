"""
Settings, highest priority first: environment variables, `.env`, then the YAML file that `CONFIG_YAML_PATH` names.

A nested setting is overridden with `__`: `DATABASE__URL` sets `database.url`. `${NAME}` in the YAML is replaced by the
environment variable NAME, or by the content of the file at path NAME (a secret mounted by Cloud Run for example).
Unknown keys and unresolved references stop the app at startup.
"""

import os
import re
from pathlib import Path
from typing import Annotated, Any, Literal, Self

from dotenv import load_dotenv
from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, SecretStr
from pydantic_settings import (
    BaseSettings,
    PydanticBaseSettingsSource,
    SettingsConfigDict,
    YamlConfigSettingsSource,
)

from shared.core.app_environment import AppEnvironment

CONFIG_VAR = "CONFIG_YAML_PATH"

NonEmptyStr = Annotated[str, Field(min_length=1)]
NonEmptySecret = Annotated[SecretStr, Field(min_length=1)]
LogLevel = Annotated[
    Literal["debug", "info", "warning", "error", "critical"],
    BeforeValidator(lambda v: v.lower() if isinstance(v, str) else v),
]


class Section(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class DatabaseSettings(Section):
    url: NonEmptySecret  # It can contain the password
    engine_args: dict[str, Any] = {}
    connect_args: dict[str, Any] = Field(default={}, repr=False)  # It can contain the password
    # "project:region:instance", to connect through the Cloud SQL connector. The url is then "postgresql://"
    cloud_sql_name: NonEmptyStr | None = None


class LocalStorageSettings(Section):
    type: Literal["local"] = "local"
    root_path: Path


class SFTPStorageSettings(Section):
    type: Literal["sftp"] = "sftp"
    host: NonEmptyStr
    port: int = 22
    username: NonEmptyStr
    password: NonEmptySecret
    root_path: Path


class S3StorageSettings(Section):
    type: Literal["s3"] = "s3"
    bucket_name: NonEmptyStr
    access_key: NonEmptyStr
    secret_key: NonEmptySecret
    endpoint_url: NonEmptyStr
    root_path: Path = Path()  # Root of the bucket


class GCSStorageSettings(Section):
    type: Literal["gcs"] = "gcs"
    bucket_name: NonEmptyStr
    project_id: NonEmptyStr
    root_path: Path = Path()  # Root of the bucket


FileStorageSettings = Annotated[
    LocalStorageSettings | SFTPStorageSettings | S3StorageSettings | GCSStorageSettings, Field(discriminator="type")
]


class Settings(BaseSettings):
    """Settings every app needs. An app adds its own in a subclass, see `api.core.config`."""

    # hide_input_in_errors: the rejected value can be a secret, and the error ends up in the logs
    model_config = SettingsConfigDict(env_nested_delimiter="__", frozen=True, hide_input_in_errors=True)

    app_name: str
    app_version: str
    app_environment: AppEnvironment = AppEnvironment.PRODUCTION  # Default to production for safety
    allowed_hosts: list[str] = []
    redirect_https: bool = False
    log_level: LogLevel = "info"
    gcp_logging: bool = False  # Shape the JSON logs for Google Cloud Logging
    # None: the app does not use it
    database: DatabaseSettings | None = None
    file_storage: FileStorageSettings | None = None

    @classmethod
    def load(cls) -> Self:
        load_dotenv()
        return cls()

    def is_dev_environment(self) -> bool:
        return self.app_environment in (AppEnvironment.LOCAL, AppEnvironment.DEVELOPMENT)

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,  # noqa: ARG003 - `load` puts .env in the environment
        file_secret_settings: PydanticBaseSettingsSource,  # noqa: ARG003
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        return init_settings, env_settings, _ExpandingYamlSource(settings_cls, yaml_file=_config_path())


def _config_path() -> Path:
    path = os.getenv(CONFIG_VAR)
    if not path or not Path(path).is_file():
        msg = f"{CONFIG_VAR} must be the path of the YAML config file, got {path!r}"
        raise RuntimeError(msg)
    return Path(path)


def expand_references(value: Any) -> Any:  # noqa: ANN401
    """Replace each `${NAME}` in the strings of a parsed YAML document."""
    if isinstance(value, dict):
        return {key: expand_references(item) for key, item in value.items()}
    if isinstance(value, list):
        return [expand_references(item) for item in value]
    if isinstance(value, str):
        return re.sub(r"\$\{([^}]+)\}", _resolve_reference, value)
    return value


def _resolve_reference(match: re.Match[str]) -> str:
    name = match.group(1)
    if env_value := os.getenv(name):
        return env_value
    if Path(name).is_file():
        return Path(name).read_text(encoding="utf-8").strip()
    msg = f"{match.group(0)} in the config is neither an environment variable nor a file"
    raise ValueError(msg)


class _ExpandingYamlSource(YamlConfigSettingsSource):
    def _read_file(self, file_path: Path) -> dict[str, Any]:
        return expand_references(super()._read_file(file_path))
