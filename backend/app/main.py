from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from app.api.router import api_router
from app.core.config import settings
from app.core.logging_security import install_log_redaction

install_log_redaction()

app = FastAPI(
    title="ClearHire API",
    version="1.0.0",
    description="Explainable Hiring Platform"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    path = request.url.path
    if path.startswith("/candidate/") or path.startswith("/auth/"):
        response.headers["Cache-Control"] = "no-store"
    return response


app.include_router(api_router)


@app.get("/")
def root():
    return {
        "message": "Welcome to ClearHire 🚀"
    }


@app.get("/health")
def health():
    return {
        "status": "healthy"
    }