from __future__ import annotations

import hashlib
import random
from collections.abc import Sequence
from datetime import UTC, date, datetime
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.models.challenge import DailyChallengeCompletion
from app.models.quran import Surah, Verse, Word
from app.models.user import User
from app.schemas.progress import (
    DailyChallengeCompleteResponse,
    DailyChallengeOption,
    DailyChallengeResponse,
)
from app.services.frequency_service import PLACEHOLDER_ROOT
from app.services.progress_service import ProgressService

logger = get_logger("services.challenge")

DAILY_CHALLENGE_XP_CORRECT = 20
DAILY_CHALLENGE_XP_WRONG = 5
OPTION_COUNT = 4


def challenge_key_for_date(on: date) -> str:
    return f"daily-{on.isoformat()}"


def challenge_seed(on: date, key: str) -> int:
    digest = hashlib.sha256(f"{on.isoformat()}|{key}".encode()).digest()
    return int.from_bytes(digest[:8], "big")


def pick_index(seed: int, count: int, salt: str) -> int:
    digest = hashlib.sha256(f"{seed}|{salt}".encode()).digest()
    return int.from_bytes(digest[:8], "big") % count


def pick_distractor_roots(
    correct_root: str, roots: Sequence[str], seed: int, count: int = 3
) -> list[str]:
    candidates = [root for root in roots if root and root != correct_root]
    random.Random(seed).shuffle(candidates)
    return candidates[:count]


class ChallengeService:
    def __init__(self, db: AsyncSession):
        self.db = db

    @staticmethod
    def _eligible() -> tuple[Any, ...]:
        return (
            Word.root.is_not(None),
            Word.root != "",
            Word.root != PLACEHOLDER_ROOT,
            Word.translation_en.is_not(None),
            Word.translation_en != "",
            Word.text_uthmani != "",
        )

    async def build_challenge(
        self,
        on: date | None = None,
        key: str | None = None,
        user_id: int | None = None,
    ) -> DailyChallengeResponse:
        challenge_date = on or datetime.now(UTC).date()
        challenge_key = key or challenge_key_for_date(challenge_date)
        seed = challenge_seed(challenge_date, challenge_key)
        eligible = self._eligible()

        count = (
            await self.db.execute(
                select(func.count(Word.id)).where(eligible[0], eligible[1], eligible[2], eligible[3], eligible[4], eligible[5])
            )
        ).scalar_one()
        if count < OPTION_COUNT:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Not enough corpus words to build a daily challenge",
            )

        row = (
            await self.db.execute(
                select(
                    Word.id,
                    Word.root,
                    Word.text_uthmani,
                    Verse.id,
                    Verse.ayah_number,
                    Verse.text_uthmani,
                    Surah.number,
                )
                .join(Verse, Verse.id == Word.verse_id)
                .join(Surah, Surah.id == Verse.surah_id)
                .where(eligible[0], eligible[1], eligible[2], eligible[3], eligible[4], eligible[5])
                .order_by(Word.id.asc())
                .offset(pick_index(seed, count, "word"))
                .limit(1)
            )
        ).one()
        word_id, root, word_text, verse_id, ayah_number, verse_text, surah_number = row

        roots = [
            value
            for value in (
                await self.db.execute(
                    select(Word.root)
                    .where(eligible[0], eligible[1], eligible[2], eligible[3], eligible[4], eligible[5])
                    .distinct()
                    .order_by(Word.root.asc())
                )
            )
            .scalars()
            .all()
            if value is not None
        ]
        correct_root = str(root)
        distractors = pick_distractor_roots(correct_root, roots, seed, OPTION_COUNT - 1)
        if len(distractors) < OPTION_COUNT - 1:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Not enough distinct corpus roots to build a daily challenge",
            )

        options = [DailyChallengeOption(id=str(word_id), text=str(root))]
        for distractor in distractors:
            other_id = (
                await self.db.execute(
                    select(Word.id)
                    .where(eligible[0], eligible[1], eligible[2], eligible[3], eligible[4], eligible[5], Word.root == distractor)
                    .order_by(Word.id.asc())
                    .limit(1)
                )
            ).scalar_one()
            options.append(DailyChallengeOption(id=str(other_id), text=str(distractor)))
        random.Random(seed).shuffle(options)

        best_score: int | None = None
        if user_id is not None:
            completion = (
                await self.db.execute(
                    select(DailyChallengeCompletion).where(
                        DailyChallengeCompletion.user_id == user_id,
                        DailyChallengeCompletion.challenge_date == challenge_date,
                    )
                )
            ).scalar_one_or_none()
            if completion is not None:
                best_score = completion.score

        return DailyChallengeResponse(
            challenge_date=challenge_date,
            challenge_key=challenge_key,
            prompt="Which root does this Quranic word come from?",
            word_id=word_id,
            word_text=word_text,
            verse_id=verse_id,
            surah_number=surah_number,
            ayah_number=ayah_number,
            verse_text_uthmani=verse_text,
            options=options,
            completed=best_score is not None,
            best_score=best_score,
        )

    async def complete(
        self, *, user_id: int, key: str, option_id: str
    ) -> DailyChallengeCompleteResponse:
        challenge_date = datetime.now(UTC).date()
        if key != challenge_key_for_date(challenge_date):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="challenge_key does not match today's challenge",
            )
        challenge = await self.build_challenge(challenge_date, key, user_id)
        valid_ids = {option.id for option in challenge.options}
        if option_id not in valid_ids:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="option_id is not part of today's challenge",
            )
        root = (
            await self.db.execute(select(Word.root).where(Word.id == challenge.word_id))
        ).scalar_one()
        correct_id = str(challenge.word_id)
        assert root is not None

        existing = (
            await self.db.execute(
                select(DailyChallengeCompletion).where(
                    DailyChallengeCompletion.user_id == user_id,
                    DailyChallengeCompletion.challenge_date == challenge_date,
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            return DailyChallengeCompleteResponse(
                challenge_date=challenge_date,
                challenge_key=key,
                correct=existing.score == 1,
                score=existing.score,
                correct_option_id=correct_id,
                xp_awarded=0,
                already_completed=True,
            )

        correct = option_id == correct_id
        score = 1 if correct else 0
        xp = DAILY_CHALLENGE_XP_CORRECT if correct else DAILY_CHALLENGE_XP_WRONG
        self.db.add(
            DailyChallengeCompletion(
                user_id=user_id,
                challenge_date=challenge_date,
                challenge_key=key,
                score=score,
            )
        )
        await self.db.flush()
        progress = ProgressService(self.db)
        user = (await self.db.execute(select(User).where(User.id == user_id))).scalar_one()
        progress.award_xp(user, xp, "challenge")
        await progress.apply_activity(user_id, challenge_date)
        await progress.check_and_award_badges(user_id)
        await self.db.commit()
        logger.info("Daily challenge completed for user_id=%d score=%d", user_id, score)
        return DailyChallengeCompleteResponse(
            challenge_date=challenge_date,
            challenge_key=key,
            correct=correct,
            score=score,
            correct_option_id=correct_id,
            xp_awarded=xp,
            already_completed=False,
        )
