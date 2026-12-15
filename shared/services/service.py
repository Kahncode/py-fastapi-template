from collections.abc import AsyncIterator, Callable

from fastapi import HTTPException, status

from shared.core.config import get_settings


# Dependency for fastapi to retrieve the singleton services, responds 503 if the config has no such service
def get_service[T](base_class: type[T]) -> Callable[[], AsyncIterator[T]]:

    async def _get_service() -> AsyncIterator[T]:
        service = get_settings().get_service(base_class)
        if service is None:
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, f"No {base_class.__name__} configured")
        async with service:
            yield service

    return _get_service
