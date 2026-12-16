import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config import settings
from controller.router_loader import register_routers
from error_handlers import register_error_handlers

logging.basicConfig(level=settings.LOG_LEVEL)

app = FastAPI(title="Singil API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

register_error_handlers(app)
register_routers(app)
