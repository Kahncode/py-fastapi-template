from pathlib import Path

import pytest
from pydantic import ValidationError

from api.core.config import ApiSettings
from shared.core.config import LocalStorageSettings
from shared.services.gcp_sql_db import GCPCloudSQLDatabaseService
from shared.services.gcs_file_storage import GCSFileStorageService
from shared.services.local_file_storage import LocalFileStorageService
from shared.services.s3_file_storage import S3FileStorageService
from shared.services.service import Services
from shared.services.sftp_file_storage import SFTPFileStorageService
from shared.services.sql_db import SQLDatabaseService

ROOT = Path(__file__).parents[2]
BASE = "app_name: test\napp_version: 1.0.0\n"


class Config:
    """Writes the YAML file that the settings load."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def load(self, text: str) -> ApiSettings:
        self.path.write_text(BASE + text, encoding="utf-8")
        return ApiSettings.load()


@pytest.fixture
def config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Config:
    path = tmp_path / "config.yaml"
    monkeypatch.setenv("CONFIG_YAML_PATH", str(path))
    return Config(path)


@pytest.mark.parametrize("path", sorted((ROOT / "api" / "config").glob("*.yaml")), ids=lambda path: path.name)
def test_every_config_file_loads(path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CONFIG_YAML_PATH", str(path))
    assert path.name == f"config.{ApiSettings.load().app_environment}.yaml"


def test_unconfigured_app_has_no_services_and_no_api_keys(config: Config) -> None:
    settings = config.load("")
    services = Services(settings)
    assert settings.api_keys == []
    assert services.database is None
    assert services.file_storage is None


def test_environment_variables_win_over_the_file(config: Config, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE__URL", "postgresql://from-env/db")
    monkeypatch.setenv("LOG_LEVEL", "WARNING")
    settings = config.load(
        "log_level: debug\ndatabase:\n  url: postgresql://from-file/db\n  engine_args: {pool_size: 3}"
    )
    assert settings.log_level == "warning"
    assert settings.database.url.get_secret_value() == "postgresql://from-env/db"
    assert settings.database.engine_args == {"pool_size": 3}


def test_references_are_replaced(config: Config, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    mounted = tmp_path / "mounted"
    mounted.write_text("from-file\n", encoding="utf-8")
    monkeypatch.setenv("SOME_KEY", "from-env")
    settings = config.load(f"api_keys: ['${{SOME_KEY}}', '${{{mounted.as_posix()}}}']")
    assert [key.get_secret_value() for key in settings.api_keys] == ["from-env", "from-file"]


def test_unresolved_reference_is_an_error(config: Config) -> None:
    with pytest.raises(ValueError, match="NOT_SET_ANYWHERE"):
        config.load("api_keys: ['${NOT_SET_ANYWHERE}']")


@pytest.mark.parametrize(
    ("text", "error"),
    [
        ("log_levle: debug", "log_levle"),
        ("file_storage: {type: local, rooth_path: ./files}", "rooth_path"),
        ("file_storage: {type: ftp, root_path: ./files}", "ftp"),
        ("api_keys: ['']", "api_keys"),
    ],
)
def test_mistakes_are_errors(config: Config, text: str, error: str) -> None:
    with pytest.raises(ValidationError, match=error):
        config.load(text)


def test_missing_file_is_an_error(config: Config) -> None:
    assert not config.path.exists()
    with pytest.raises(RuntimeError, match="CONFIG_YAML_PATH"):
        ApiSettings.load()


def test_secrets_are_not_in_the_representation(config: Config) -> None:
    hidden = "hidden"
    settings = config.load(
        f"api_keys: [{hidden}]\ndatabase: {{url: 'postgresql://user:{hidden}@h/db', connect_args: {{password: {hidden}}}}}"
    )
    assert settings.database.connect_args == {"password": hidden}
    assert hidden not in repr(settings)


def test_rejected_value_is_not_in_the_error(config: Config) -> None:
    with pytest.raises(ValidationError, match="passwrod") as error:
        config.load("database: {url: 'postgresql://h/db', passwrod: hidden}")
    assert "hidden" not in str(error.value)


@pytest.mark.parametrize(
    ("text", "service"),
    [
        ("{type: local, root_path: ./files}", LocalFileStorageService),
        ("{type: sftp, host: h, username: u, password: p, root_path: /files}", SFTPFileStorageService),
        ("{type: s3, bucket_name: b, access_key: a, secret_key: s, endpoint_url: 'https://s3'}", S3FileStorageService),
        ("{type: gcs, bucket_name: b, project_id: p}", GCSFileStorageService),
    ],
)
def test_file_storage_is_the_configured_one(config: Config, text: str, service: type) -> None:
    assert type(Services(config.load(f"file_storage: {text}")).file_storage) is service


@pytest.mark.parametrize(
    ("text", "service"),
    [
        ("{url: 'postgresql://h/db'}", SQLDatabaseService),
        ("{url: 'postgresql://', cloud_sql_name: 'p:r:i'}", GCPCloudSQLDatabaseService),
    ],
)
def test_database_is_the_configured_one(config: Config, text: str, service: type) -> None:
    assert type(Services(config.load(f"database: {text}")).database) is service


def test_local_storage_defaults_its_type() -> None:
    assert LocalStorageSettings(root_path="files").type == "local"
