"""FastAPI application entry point for the AI-Powered Invoice & Payment Reconciliation System."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import dashboard, invoices, payments, reconciliation, reports
from app.core.config import get_settings
from app.db.database import init_db


settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    settings.invoice_upload_dir.mkdir(parents=True, exist_ok=True)
    settings.payment_upload_dir.mkdir(parents=True, exist_ok=True)
    yield


app = FastAPI(
    title=settings.APP_NAME,
    description=(
        "Intelligent invoice OCR extraction, payment ingestion, AI-assisted reconciliation, "
        "manual discrepancy review, and downloadable reporting API."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(dashboard.router)
app.include_router(invoices.router)
app.include_router(payments.router)
app.include_router(reconciliation.router)
app.include_router(reports.router)


@app.get("/api/health", tags=["Health"])
def health_check():
    return {
        "status": "healthy",
        "app": settings.APP_NAME,
        "environment": settings.APP_ENV,
        "database_dialect": settings.DATABASE_URL.split(":")[0],
    }
