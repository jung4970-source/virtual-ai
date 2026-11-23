import hmac
import os

from fastapi import HTTPException, Security, status
from fastapi.security import APIKeyHeader


admin_api_key_header = APIKeyHeader(
    name="X-Admin-API-Key",
    auto_error=False,
)


async def require_admin_api_key(
    provided_key: str | None = Security(admin_api_key_header),
) -> None:
    expected_key = os.environ.get("VIRTUAL_AI_ADMIN_API_KEY")

    if not expected_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Admin authentication is not configured",
        )

    if not provided_key or not hmac.compare_digest(
        provided_key.encode("utf-8"),
        expected_key.encode("utf-8"),
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid admin API key",
            headers={"WWW-Authenticate": "APIKey"},
        )
