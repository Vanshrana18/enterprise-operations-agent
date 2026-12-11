"""Version 1 of the public API (base path ``/api/v1``)."""

from fastapi import APIRouter

from app.api.v1 import incidents, services

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(services.router)
api_router.include_router(incidents.router)
