from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes_appointments import router as appointments_router
from app.api.routes_crm import router as crm_router
from app.api.routes_knowledge import router as knowledge_router
from app.api.routes_settings import router as settings_router
from app.api.ws_voice import router as voice_router
from app.config import settings
from app.db.repository import repository
from app.services.seed_service import seed_initial_data


@asynccontextmanager
async def lifespan(app: FastAPI):
    await repository.initialize()
    await seed_initial_data()
    yield


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(voice_router)
app.include_router(crm_router)
app.include_router(appointments_router)
app.include_router(knowledge_router)
app.include_router(settings_router)


@app.get("/health")
async def health_check():
    return {
        "status": "ok",
        "app": settings.app_name,
        "database_mode": repository.backend_mode,
        "gemini_enabled": settings.use_gemini,
    }
