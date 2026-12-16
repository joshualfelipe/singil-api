"""Auth business logic (spec 8, 11e)."""

import jwt
from fastapi import HTTPException, status
from pydantic import ValidationError

from config import settings
from dto.auth_dto import CurrentUser, MeResponse, ProfileResponse
from error_handlers import ApiError
from dto.groups_dto import GroupSummary
from repository import groups_repository, profiles_repository

TOKEN_ALGORITHM = "HS256"
TOKEN_AUDIENCE = "authenticated"


def _unauthorized(message: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=message,
        headers={"WWW-Authenticate": "Bearer"},
    )


def _decode_claims(token: str) -> dict:
    secret = settings.SUPABASE_JWT_SECRET
    if not secret:
        # Never verify against an empty key: anyone could sign such a token
        raise ApiError(500, "AUTH_NOT_CONFIGURED", "Authentication is not configured.")
    try:
        return jwt.decode(
            token,
            secret,
            algorithms=[TOKEN_ALGORITHM],
            audience=TOKEN_AUDIENCE,
            options={"require": ["exp", "sub"]},
        )
    except jwt.ExpiredSignatureError:
        raise _unauthorized("Token has expired.")
    except jwt.InvalidTokenError:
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
    row = profiles_repository.get_profile(user.user_id)
    if row is None:
        profiles_repository.create_profile(
            user.user_id, user.name, user.email, user.avatar_url
        )
        row = profiles_repository.get_profile(user.user_id)
    return ProfileResponse.model_validate(row)


def get_me(user: CurrentUser) -> MeResponse:
    """The caller's profile and the groups they belong to."""
    profile = get_or_create_profile(user)
    rows = groups_repository.list_user_groups(user.user_id)
    groups = [GroupSummary(**row) for row in rows]
    return MeResponse(**profile.model_dump(), groups=groups)
