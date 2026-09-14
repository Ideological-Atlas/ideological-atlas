from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from mangum import Mangum

from app.api.routers import (
    admin,
    answers,
    auth,
    geography,
    ideologies,
    performance,
    structure,
    users,
)
from app.core.config import settings
from app.core.errors import register_exception_handlers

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

for module in (performance, auth, users, geography, structure, ideologies, answers, admin):
    app.include_router(module.router)


@app.get("/api/health/", tags=["health"])
def health() -> dict[str, str]:
    return {"status": "ok", "environment": settings.environment}


handler = Mangum(app, lifespan="off")
