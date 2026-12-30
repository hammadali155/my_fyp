from __future__ import annotations

P_INITIAL = 0.2
P_LEARN = 0.15
P_SLIP = 0.1
MASTERY_THRESHOLD = 0.95
MIN_ATTEMPTS = 5


def update_mastery(score: float, correct: bool, option_count: int) -> float:
    """Bayesian Knowledge Tracing: probability the learner knows the concept."""
    guess = 1 / max(option_count, 2)
    if correct:
        known = score * (1 - P_SLIP)
        unknown = (1 - score) * guess
    else:
        known = score * P_SLIP
        unknown = (1 - score) * (1 - guess)
    posterior = known / (known + unknown)
    return posterior + (1 - posterior) * P_LEARN


def is_mastered(score: float, attempts: int) -> bool:
    return score >= MASTERY_THRESHOLD and attempts >= MIN_ATTEMPTS
