import logging
import threading

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from mangum import Mangum

from app.api.routers import (
    admin,
    answers,
    auth,
    connected,
    events,
    geography,
    ideologies,
    performance,
    structure,
    users,
)
from app.core.config import settings
from app.core.errors import register_exception_handlers
from app.services.content_cache import get_content
from app.services.profile_index import profile_index

logger = logging.getLogger(__name__)


def warm_content_cache() -> None:
    """Load the catalogue and the heavy profile partition in the background.

    The profile partition holds every documented axis, so its first read is
    slow. Warming it at boot keeps the first comparison or entity detail from
    paying that cost while the encyclopedia list, which only needs entities,
    stays instant either way.
    """
    try:
        profile_index(get_content())
        logger.info("Content cache warmed")
    except Exception:  # pragma: no cover - never break startup on a warm-up
        logger.warning("Content cache warm-up failed", exc_info=True)


if settings.environment == "local":
    threading.Thread(target=warm_content_cache, name="content-warmup", daemon=True).start()

app = FastAPI(
    title=f"{settings.project_name} API",
    description=(
        f"Complete documentation of the {settings.project_name} API. "
        "Here you can explore the available endpoints, authentication methods, "
        "and data structures."
    ),
    version="1.0.0",
    openapi_url="/api/schema/",
    docs_url="/api/schema/swagger-ui/",
    redoc_url="/api/schema/redoc/",
)

register_exception_handlers(app)

app.add_middleware(GZipMiddleware, minimum_size=1000, compresslevel=5)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

for module in (
    connected,
    performance,
    auth,
    users,
    geography,
    structure,
    ideologies,
    answers,
    events,
    admin,
):
    app.include_router(module.router)


@app.get("/api/health/", tags=["health"])
def health() -> dict[str, str]:
    return {"status": "ok", "environment": settings.environment}


handler = Mangum(app, lifespan="off")
