"""Auth routes (spec 7.1)."""

from fastapi import APIRouter, Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from dto.auth_dto import (
    CurrentUser,
    MeResponse,
    UpdateProfileRequest,
    UpdateProfileResponse,
)
from handler import auth_handler

router = APIRouter(tags=["Auth"])
security = HTTPBearer()


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
) -> CurrentUser:
    return auth_handler.decode_token(credentials.credentials)


def get_admin_user(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    return auth_handler.require_admin(user)


@router.get("/me", response_model=MeResponse)
def me(user: CurrentUser = Depends(get_current_user)):
    return auth_handler.get_me(user)


@router.patch("/me", response_model=UpdateProfileResponse)
def update_me(
    body: UpdateProfileRequest, user: CurrentUser = Depends(get_current_user)
):
    return auth_handler.update_name(user, body.name)
