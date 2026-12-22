import hmac
import os
from typing import Annotated

from fastapi import HTTPException, Security
from fastapi.security import APIKeyHeader

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def require_api_key(
    api_key: Annotated[str | None, Security(api_key_header)],
) -> None:
    expected_api_key = os.getenv("ASSET_API_KEY")
    if not expected_api_key:
        raise HTTPException(
            status_code=503,
            detail="Asset API authentication is not configured",
        )
    if api_key is None or not hmac.compare_digest(api_key, expected_api_key):
        raise HTTPException(status_code=401, detail="Invalid or missing API key")
