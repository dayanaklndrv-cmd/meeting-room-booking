from fastapi import FastAPI

from src.core.config import get_settings
from src.core.error_handlers import register_error_handlers
from src.core.lifespan import lifespan
from src.routers.auth import router as auth_router
from src.routers.resource import router as resource_router

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    description="API for meeting room reservations",
    version=settings.app_version,
    debug=False,
    lifespan=lifespan,
)

register_error_handlers(app)

app.include_router(
    auth_router,
    prefix=settings.api_prefix,
)

app.include_router(
    resource_router,
    prefix=settings.api_prefix,
)
