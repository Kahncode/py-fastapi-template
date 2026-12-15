from pathlib import Path
from unittest.mock import Mock

import pytest

from shared.core.config import Settings
from shared.services.file_storage import FileStorageService
from shared.services.sftp_file_storage import SFTPFileStorageService

LOCAL = "shared.services.local_file_storage.LocalFileStorageService"
SFTP = {"root_path": "/files"} | {key: f"any-{key}" for key in ("host", "username", "password")}


def test_service_is_built_from_the_config(tmp_path: Path) -> None:
    settings = Settings(services=[{"type": LOCAL, "root_path": str(tmp_path)}])
    assert settings.get_service(FileStorageService).root_path == tmp_path


def test_misspelled_service_key_fails_at_startup() -> None:
    with pytest.raises(TypeError, match="rooth_path"):
        Settings(services=[{"type": LOCAL, "rooth_path": "./files"}])


def test_unrelated_variable_in_dotenv_is_accepted(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / ".env").write_text("SOMETHING_ELSE=1\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    Settings()


async def test_upload_file_returns_whether_it_succeeded(temp_file_storage: FileStorageService) -> None:
    assert await temp_file_storage.upload_file(b"content", "txt") is True
    assert await temp_file_storage.upload_file(b"content", "txt") is False  # already there


@pytest.mark.parametrize("already_there", [True, False])
async def test_sftp_upload(*, already_there: bool) -> None:
    service = SFTPFileStorageService(**SFTP)
    service.ensure_connection = Mock()
    service.sftp_client = Mock()
    service.sftp_client.open = Mock(return_value=Mock(__enter__=Mock(), __exit__=Mock(return_value=False)))
    if not already_there:
        service.sftp_client.stat.side_effect = FileNotFoundError
    assert await service.upload_file_with_id("abcdef12", b"content", "txt") is not already_there
    assert service.sftp_client.open.called is not already_there


def test_sftp_default_port() -> None:
    assert SFTPFileStorageService(**SFTP).port == 22  # noqa: PLR2004
