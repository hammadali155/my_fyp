from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.admin import router as admin_router
from app.api.v1.auth import router as auth_router
from app.api.v1.bookmarks import router as bookmarks_router
from app.api.v1.curriculum import router as curriculum_router
from app.api.v1.decks import router as decks_router
from app.api.v1.health import router as health_router
from app.api.v1.morphology import router as morphology_router
from app.api.v1.nahw import router as nahw_router
from app.api.v1.notifications import router as notifications_router
from app.api.v1.path import router as path_router
from app.api.v1.progress import challenge_router
from app.api.v1.progress import router as progress_router
from app.api.v1.quran import router as quran_router
from app.api.v1.srs import router as srs_router
from app.api.v1.tutor import router as tutor_router

api_router = APIRouter()

api_router.include_router(health_router)
api_router.include_router(admin_router)
api_router.include_router(auth_router)
api_router.include_router(bookmarks_router)
api_router.include_router(curriculum_router)
api_router.include_router(decks_router)
api_router.include_router(progress_router)
api_router.include_router(challenge_router)
api_router.include_router(nahw_router)
api_router.include_router(notifications_router)
api_router.include_router(quran_router)
api_router.include_router(morphology_router)
api_router.include_router(path_router)
api_router.include_router(srs_router)
api_router.include_router(tutor_router)
