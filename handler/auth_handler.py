"""Auth business logic (spec 8, 11e)."""

from functools import lru_cache
from uuid import UUID

import jwt
from fastapi import HTTPException, status
from pydantic import ValidationError

from config import settings
from dto.auth_dto import (
    CurrentUser,
    MeResponse,
    ProfileResponse,
    UpdateProfileResponse,
)
from error_handlers import ApiError
from repository import profiles_repository

TOKEN_ALGORITHMS = ["ES256", "RS256"]
TOKEN_AUDIENCE = "authenticated"


def _unauthorized(message: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=message,
        headers={"WWW-Authenticate": "Bearer"},
    )


def _not_configured() -> ApiError:
    return ApiError(500, "AUTH_NOT_CONFIGURED", "Authentication is not configured.")


@lru_cache
def _jwks_client(jwks_url: str) -> jwt.PyJWKClient:
    return jwt.PyJWKClient(jwks_url)


def _signing_key(token: str):
    """The public key Supabase signed this token with, fetched from its JWKS."""
    if not settings.SUPABASE_URL:
        raise _not_configured()
    jwks_url = f"{settings.SUPABASE_URL.rstrip('/')}/auth/v1/.well-known/jwks.json"
    return _jwks_client(jwks_url).get_signing_key_from_jwt(token).key


def _issuer() -> str:
    return f"{settings.SUPABASE_URL.rstrip('/')}/auth/v1"


def _decode_claims(token: str) -> dict:
    try:
        return jwt.decode(
            token,
            _signing_key(token),
            algorithms=TOKEN_ALGORITHMS,
            audience=TOKEN_AUDIENCE,
            issuer=_issuer(),
            options={"require": ["exp", "sub", "iss"]},
        )
    except jwt.ExpiredSignatureError:
        raise _unauthorized("Token has expired.")
    except jwt.PyJWKClientConnectionError:
        raise ApiError(503, "AUTH_UNAVAILABLE", "Could not reach the auth service.")
    except jwt.PyJWTError:
        raise _unauthorized("Invalid token.")


def _display_name(claims: dict) -> str:
    metadata = claims.get("user_metadata") or {}
    email = claims.get("email") or ""
    return metadata.get("full_name") or metadata.get("name") or email.split("@")[0]


def decode_token(token: str) -> CurrentUser:
    """Verify the Supabase JWT and return the CurrentUser."""
    claims = _decode_claims(token)
    metadata = claims.get("user_metadata") or {}
    try:
        return CurrentUser(
            user_id=claims["sub"],
            email=claims.get("email"),
            name=_display_name(claims),
            avatar_url=metadata.get("avatar_url") or metadata.get("picture"),
        )
    except ValidationError:
        raise _unauthorized("Invalid token.")


def get_or_create_profile(user: CurrentUser) -> ProfileResponse:
    """Return the profile, creating it from token claims on first sign-in."""
    row = profiles_repository.get_or_create_profile(
        user.user_id, user.name, user.email, user.avatar_url
    )
    return ProfileResponse.model_validate(row)


def is_admin(user: CurrentUser) -> bool:
    """Whether the signed-in email is on the ADMIN_EMAILS list."""
    return user.email.lower() in settings.admin_email_list


def require_admin(user: CurrentUser) -> CurrentUser:
    """The user, or 403 when they are not an admin."""
    if not is_admin(user):
        raise ApiError(403, "NOT_ADMIN", "Admin access only")
    return user


def admin_ids_among(user_ids: list[UUID]) -> set[UUID]:
    """Which of these people are admins; no query when there are none configured."""
    emails = sorted(settings.admin_email_list)
    if not emails or not user_ids:
        return set()
    return profiles_repository.get_ids_by_email(user_ids, emails)


def reject_admin(user: CurrentUser) -> None:
    """Admins manage groups but never belong to one."""
    if is_admin(user):
        raise ApiError(403, "ADMIN_CANNOT_JOIN", "Admin accounts can't be in groups")


def get_me(user: CurrentUser) -> MeResponse:
    """The caller's profile and the groups they belong to, in one query."""
    row = profiles_repository.get_me(
        user.user_id, user.name, user.email, user.avatar_url
    )
    return MeResponse.model_validate({**row, "is_admin": is_admin(user)})


def update_name(user: CurrentUser, name: str) -> UpdateProfileResponse:
    """Change the display name; other people see it everywhere, as names are read live."""
    row = profiles_repository.update_name(user.user_id, name)
    if row is None:
        raise ApiError(404, "PROFILE_NOT_FOUND", "Profile not found.")
    return UpdateProfileResponse(item=ProfileResponse.model_validate(row))
