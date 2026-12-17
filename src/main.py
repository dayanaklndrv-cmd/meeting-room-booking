from fastapi import FastAPI

from src.core.config import get_settings
from src.core.error_handlers import register_error_handlers
from src.core.lifespan import lifespan
from src.routers.auth import router as auth_router
from src.routers.booking import availability_router
from src.routers.booking import router as booking_router
from src.routers.health import router as health_router
from src.routers.report import router as report_router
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

app.include_router(
    health_router,
    prefix=settings.api_prefix,
)

app.include_router(
    health_router,
    include_in_schema=False,
)

app.include_router(booking_router, prefix=settings.api_prefix)
app.include_router(availability_router, prefix=settings.api_prefix)

app.include_router(report_router, prefix=settings.api_prefix)


from src.core.openapi import configure_openapi

configure_openapi(app)


from src.core.openapi import configure_openapi

configure_openapi(app)
