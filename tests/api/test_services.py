from unittest.mock import Mock

import pytest

from shared.core.config import SFTPStorageSettings
from shared.services.file_storage import FileStorageService
from shared.services.sftp_file_storage import SFTPFileStorageService


async def test_upload_file_returns_whether_it_succeeded(temp_file_storage: FileStorageService) -> None:
    assert await temp_file_storage.upload_file(b"content", "txt") is True
    assert await temp_file_storage.upload_file(b"content", "txt") is False  # already there


@pytest.mark.parametrize("already_there", [True, False])
async def test_sftp_upload(*, already_there: bool) -> None:
    service = SFTPFileStorageService(
        SFTPStorageSettings(host="host", username="user", password="any", root_path="/files")  # noqa: S106
    )
    service.ensure_connection = Mock()
    service.sftp_client = Mock()
    service.sftp_client.open = Mock(return_value=Mock(__enter__=Mock(), __exit__=Mock(return_value=False)))
    if not already_there:
        service.sftp_client.stat.side_effect = FileNotFoundError
    assert await service.upload_file_with_id("abcdef12", b"content", "txt") is not already_there
    assert service.sftp_client.open.called is not already_there
