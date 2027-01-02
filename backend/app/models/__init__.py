from __future__ import annotations

from app.models.admin_audit import AdminAudit
from app.models.badge import Badge, UserBadge
from app.models.bookmark import Bookmark
from app.models.challenge import DailyChallengeCompletion
from app.models.chat import ChatMessage, ChatSession
from app.models.curriculum import (
    Concept,
    ConceptExample,
    ConceptExercise,
    ConceptMastery,
    ConceptPrerequisite,
)
from app.models.deck import Deck
from app.models.notification import Notification, NotificationSettings
from app.models.path import (
    AssessmentAttempt,
    Lesson,
    LessonPrerequisite,
    LessonWord,
    QuizAnswer,
    QuizAttempt,
    UserLesson,
)
from app.models.quran import NahwAnnotation, Surah, Verse, Word, WordPart
from app.models.srs import SRSCard, SRSReviewLog
from app.models.user import PasswordReset, RefreshToken, User
from app.models.xp_event import XPEvent

__all__ = [
    "AdminAudit",
    "User",
    "PasswordReset",
    "RefreshToken",
    "Surah",
    "Verse",
    "Word",
    "WordPart",
    "NahwAnnotation",
    "Bookmark",
    "ChatMessage",
    "ChatSession",
    "Deck",
    "Notification",
    "NotificationSettings",
    "SRSCard",
    "SRSReviewLog",
    "Badge",
    "UserBadge",
    "Lesson",
    "LessonPrerequisite",
    "LessonWord",
    "UserLesson",
    "AssessmentAttempt",
    "QuizAttempt",
    "QuizAnswer",
    "XPEvent",
    "DailyChallengeCompletion",
    "Concept",
    "ConceptExample",
    "ConceptExercise",
    "ConceptMastery",
    "ConceptPrerequisite",
]
