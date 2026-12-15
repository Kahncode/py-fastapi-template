"""The services an app uses, built from its settings, and the FastAPI dependencies that give them to routes."""

from collections.abc import AsyncIterator

from fastapi import HTTPException, status
from starlette.requests import HTTPConnection

from shared.core.config import (
    DatabaseSettings,
    FileStorageSettings,
    GCSStorageSettings,
    LocalStorageSettings,
    S3StorageSettings,
    Settings,
    SFTPStorageSettings,
)
from shared.services.file_storage import FileStorageService
from shared.services.sql_db import SQLDatabaseService

# Implementations are imported only when the config selects them: their libraries are optional


def open_database(config: DatabaseSettings) -> SQLDatabaseService:
    if config.cloud_sql_name:
        from shared.services.gcp_sql_db import GCPCloudSQLDatabaseService  # noqa: PLC0415

        return GCPCloudSQLDatabaseService(config)
    return SQLDatabaseService(config)


def open_file_storage(config: FileStorageSettings) -> FileStorageService:
    match config:
        case LocalStorageSettings():
            from shared.services.local_file_storage import LocalFileStorageService  # noqa: PLC0415

            return LocalFileStorageService(config)
        case SFTPStorageSettings():
            from shared.services.sftp_file_storage import SFTPFileStorageService  # noqa: PLC0415

            return SFTPFileStorageService(config)
        case S3StorageSettings():
            from shared.services.s3_file_storage import S3FileStorageService  # noqa: PLC0415

            return S3FileStorageService(config)
        case GCSStorageSettings():
            from shared.services.gcs_file_storage import GCSFileStorageService  # noqa: PLC0415

            return GCSFileStorageService(config)


class Services:
    """One instance per app, in `app.state.services`. A service the config leaves out is None."""

    def __init__(self, settings: Settings) -> None:
        self.database = open_database(settings.database) if settings.database else None
        self.file_storage = open_file_storage(settings.file_storage) if settings.file_storage else None

    async def close(self) -> None:
        """Release the connections, when the app stops."""
        if self.database:
            await self.database.disconnect()


async def get_database(connection: HTTPConnection) -> AsyncIterator[SQLDatabaseService]:
    """Route dependency: the database, with a session for this request. Responds 503 if none is configured."""
    database: SQLDatabaseService | None = connection.app.state.services.database
    if database is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "No database configured")
    async with database:
        yield database


async def get_file_storage(connection: HTTPConnection) -> FileStorageService:
    """Route dependency: the file storage. Responds 503 if none is configured."""
    file_storage: FileStorageService | None = connection.app.state.services.file_storage
    if file_storage is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "No file storage configured")
    return file_storage
