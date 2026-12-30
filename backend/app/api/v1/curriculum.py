from __future__ import annotations

from fastapi import APIRouter, Path

from app.core.deps import CurrentUser, DbSession
from app.core.logging import get_logger
from app.schemas.curriculum import (
    ConceptDetailResponse,
    ConceptListResponse,
    ExerciseAnswerRequest,
    ExerciseAnswerResponse,
    PracticeResponse,
    SurahGoalResponse,
)
from app.services.curriculum_service import CurriculumService

router = APIRouter(prefix="/curriculum", tags=["Curriculum"])
logger = get_logger("api.curriculum")


@router.get(
    "/concepts",
    response_model=ConceptListResponse,
    summary="List grammar concepts with the learner's mastery and lock state",
)
async def list_concepts(db: DbSession, current_user: CurrentUser) -> ConceptListResponse:
    return await CurriculumService(db).list_concepts(current_user)


@router.get(
    "/concepts/{slug}",
    response_model=ConceptDetailResponse,
    summary="Get one concept's rule and worked verses; 409 when locked",
)
async def get_concept(
    slug: str, db: DbSession, current_user: CurrentUser
) -> ConceptDetailResponse:
    return await CurriculumService(db).get_concept(current_user, slug)


@router.post(
    "/concepts/{slug}/practice",
    response_model=PracticeResponse,
    summary="Get five corpus exercises for a concept, without the answers",
)
async def practice(slug: str, db: DbSession, current_user: CurrentUser) -> PracticeResponse:
    return await CurriculumService(db).practice(current_user, slug)


@router.post(
    "/exercises/{exercise_id}/answer",
    response_model=ExerciseAnswerResponse,
    summary="Grade one exercise and update concept mastery",
)
async def answer_exercise(
    exercise_id: int,
    req: ExerciseAnswerRequest,
    db: DbSession,
    current_user: CurrentUser,
) -> ExerciseAnswerResponse:
    return await CurriculumService(db).answer(current_user, exercise_id, req.option_id)


@router.get(
    "/goals/{surah_number}",
    response_model=SurahGoalResponse,
    summary="Get a surah goal: its verses, concepts and the learner's progress",
)
async def get_goal(
    db: DbSession,
    current_user: CurrentUser,
    surah_number: int = Path(ge=1, le=114),
) -> SurahGoalResponse:
    return await CurriculumService(db).get_goal(current_user, surah_number)
