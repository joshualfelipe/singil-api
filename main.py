import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config import settings
from controller.router_loader import register_routers
from error_handlers import register_error_handlers
from service import db_service
from service.security import register_security

logging.basicConfig(level=settings.LOG_LEVEL)


@asynccontextmanager
async def lifespan(app: FastAPI):
    db_service.open_pool()
    yield
    db_service.close_pool()


# The interactive docs and schema are for development only
DOCS_OFF = {"docs_url": None, "redoc_url": None, "openapi_url": None}

app = FastAPI(
    title="Singil API",
    lifespan=lifespan,
    **(DOCS_OFF if settings.ENV == "production" else {}),
)

# Added first so it sits inside CORS: a 429 still carries the CORS headers
register_security(app)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "If-None-Match", "Idempotency-Key"],
    expose_headers=["ETag"],
)

register_error_handlers(app)
register_routers(app)
