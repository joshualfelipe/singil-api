"""Auth routes (spec 7.1).

No `router` is defined yet, so router_loader skips this file.
"""

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from dto.auth_dto import CurrentUser
from handler import auth_handler

security = HTTPBearer()


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
) -> CurrentUser:
    return auth_handler.decode_token(credentials.credentials)


# TODO: GET /me: profile, created on first sign-in
