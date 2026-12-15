from functools import cache

from pydantic import Field

from shared.core.config import NonEmptySecret, Settings


class ApiSettings(Settings):
    # Keys accepted as bearer tokens. None by default: every authenticated route then responds 401
    api_keys: list[NonEmptySecret] = Field(default_factory=list)


@cache
def get_settings() -> ApiSettings:
    return ApiSettings.load()
