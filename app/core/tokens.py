from datetime import UTC, datetime, timedelta

import jwt

from app.core.config import get_settings

settings = get_settings()

def create_access_token(subject: str) -> str:
    """Create a signed JWT access token."""
    expires_at = datetime.now(UTC) + timedelta(
        minutes=settings.access_token_expire_minutes
    )

    payload = {
        "sub": subject,
        "exp": expires_at,
        "iat": datetime.now(UTC),
    }

    return jwt.encode(
        payload,
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )