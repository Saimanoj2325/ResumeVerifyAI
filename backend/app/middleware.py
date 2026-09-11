import os
from typing import Dict, Any, Optional
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import jwt, JWTError
from app.config import settings

# HTTPBearer security scheme registers the lock icon in Swagger docs
security = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
) -> Dict[str, Any]:
    """
    FastAPI dependency that extracts and validates a Supabase JWT from the
    Authorization header.

    Bypasses authentication entirely when MOCK_AUTH=true is set in .env,
    which is the recommended setting for local development.
    """
    # ── Development bypass ────────────────────────────────────────────────────
    if settings.MOCK_AUTH:
        return {
            "sub":   "mock-user-dev-12345",
            "email": "dev@resumeverify.ai",
            "role":  "authenticated",
        }

    # ── Production JWT validation ─────────────────────────────────────────────
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authorization header is missing or malformed.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token  = credentials.credentials
    secret = settings.SUPABASE_JWT_SECRET or settings.SUPABASE_SERVICE_KEY

    if not secret:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Authentication secret is not configured on the server.",
        )

    try:
        payload = jwt.decode(
            token,
            secret,
            algorithms=["HS256"],
            options={"verify_aud": False},
        )
        return payload
    except JWTError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid or expired token: {str(e)}",
            headers={"WWW-Authenticate": "Bearer"},
        )
