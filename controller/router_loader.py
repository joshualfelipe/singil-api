import importlib
import pkgutil

from fastapi import FastAPI

import controller as controller_package

API_PREFIX = "/api/v1"
UNPREFIXED_MODULES = {"health_controller"}


def register_routers(app: FastAPI) -> None:
    """Include every `router` found in a module of the controller package."""
    for _, module_name, _ in pkgutil.iter_modules(controller_package.__path__):
        if module_name == "router_loader":
            continue

        module = importlib.import_module(f"controller.{module_name}")
        router = getattr(module, "router", None)
        if router is None:
            continue

        prefix = "" if module_name in UNPREFIXED_MODULES else API_PREFIX
        app.include_router(router, prefix=prefix)
