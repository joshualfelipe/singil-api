"""Auth routes (spec 7.1)."""

from fastapi import APIRouter, Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from dto.auth_dto import CurrentUser, ProfileResponse
from handler import auth_handler

router = APIRouter(tags=["Auth"])
security = HTTPBearer()


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
) -> CurrentUser:
    return auth_handler.decode_token(credentials.credentials)


@router.get("/me", response_model=ProfileResponse)
def me(user: CurrentUser = Depends(get_current_user)):
    return auth_handler.get_or_create_profile(user)
