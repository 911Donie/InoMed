from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import ai, ai_engine, auth, care, care_loop, documents, ehr, features, rehearsal, users_admin
from app.core.config import get_settings
from app.database.session import Base, SessionLocal, engine
import app.models  # noqa: F401
from app.services.seed_care_loop import seed_care_loop_data
from app.services.seed_demo import seed_demo_data
from app.services.seed_features import seed_feature_data

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    if settings.APP_ENV == "development":
        db = SessionLocal()
        try:
            seed_demo_data(db)
            seed_feature_data(db)
            seed_care_loop_data(db)
        finally:
            db.close()
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    description="InoMed — unified patient-doctor portal: EHR, prescriptions, prevention, symptom tracking & follow-ups",
    openapi_url=f"{settings.API_V1_PREFIX}/openapi.json",
    docs_url=f"{settings.API_V1_PREFIX}/docs",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def security_headers_middleware(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
    if request.url.path.startswith(settings.API_V1_PREFIX):
        response.headers.setdefault("Cache-Control", "no-store")
    return response


@app.exception_handler(Exception)
async def safe_exception_handler(request: Request, exc: Exception):
    # Never leak stack traces or sensitive clinical details in API error responses
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal processing error occurred. Please try again or contact support."},
    )


@app.get("/health")
def health_check():
    return {"status": "ok", "service": settings.APP_NAME, "environment": settings.APP_ENV}


prefix = settings.API_V1_PREFIX
app.include_router(auth.router, prefix=prefix)
app.include_router(users_admin.router, prefix=prefix)
app.include_router(ehr.router, prefix=prefix)
app.include_router(documents.router, prefix=prefix)
app.include_router(care.router, prefix=prefix)
app.include_router(ai.router, prefix=prefix)
app.include_router(features.router, prefix=prefix)
app.include_router(care_loop.router, prefix=prefix)
app.include_router(rehearsal.router, prefix=prefix)
app.include_router(ai_engine.router, prefix=prefix)

