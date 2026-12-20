from fastapi import FastAPI

from app.api.v1.ticket_messages import router as ticket_messages_router
from app.api.v1.tickets import router as tickets_router
from app.api.v1.users import router as users_router
from app.core.config import get_settings

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="An AI-assisted customer support platform.",
    debug=settings.debug,
)

app.include_router(users_router, prefix="/api/v1")
app.include_router(tickets_router, prefix="/api/v1")
app.include_router(ticket_messages_router, prefix="/api/v1")


@app.get("/", tags=["Health"])
async def root() -> dict[str, str]:
    return {
        "message": "Welcome to SupportFlow API",
        "status": "operational",
        "version": settings.app_version,
    }


@app.get("/health", tags=["Health"])
async def health_check() -> dict[str, str]:
    return {"status": "healthy"}