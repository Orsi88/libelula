"""FastAPI entry point: uvicorn app.main:app --reload"""
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.audit.router import router as audit
from app.auth.router import router as auth
from app.collection.router import router as collection
from app.devices.ingest import router as device_ingest
from app.devices.router import router as devices
from app.images.router import router as images
from app.ml_models.router import router as ml_models
from app.occurrences.router import router as occurrences
from app.organizations.router import router as organizations
from app.projects.router import router as projects
from app.reports.router import router as reports
from app.users.router import router as users

app = FastAPI(title="Libélula API", version="0.1.0")

for r in (auth, users, organizations, projects, devices, device_ingest, collection, images, ml_models, occurrences, reports, audit):
    app.include_router(r, prefix="/api")


# CORS_ORIGINS is optional, so the app imports without a full .env (tests, tools)
if origins := [o.strip() for o in os.environ.get("CORS_ORIGINS", "").split(",") if o.strip()]:
    app.add_middleware(CORSMiddleware, allow_origins=origins, allow_credentials=True,
                       allow_methods=["*"], allow_headers=["*"])


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok"}
