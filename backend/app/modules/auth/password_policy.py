from __future__ import annotations

from dataclasses import dataclass

SPECIAL_CHARACTERS: frozenset[str] = frozenset("!@#$%^&*()-_=+[]{}|;:,.<>?/~`")
COMMON_WEAK_PASSWORDS: frozenset[str] = frozenset(
    {
        "password1!",
        "qwerty123!",
        "admin123!",
        "welcome1!",
        "letmein123!",
        "12345678a!",
        "passw0rd!",
    }
)


@dataclass(frozen=True, slots=True)
class PasswordCheckResult:
    valid: bool
    violations: tuple[str, ...]
    strength_score: int


class PasswordPolicy:
    """Domain policy validating password complexity and weak-password rejection."""

    MIN_LENGTH: int = 8
    MAX_LENGTH: int = 64

    @classmethod
    def evaluate(cls, password: str) -> PasswordCheckResult:
        violations: list[str] = []
        length = len(password)
        if length < cls.MIN_LENGTH:
            violations.append("TOO_SHORT")
        if length > cls.MAX_LENGTH:
            violations.append("TOO_LONG")
        if not any(ch.isupper() for ch in password):
            violations.append("MISSING_UPPERCASE")
        if not any(ch.islower() for ch in password):
            violations.append("MISSING_LOWERCASE")
        if not any(ch.isdigit() for ch in password):
            violations.append("MISSING_DIGIT")
        if not any(ch in SPECIAL_CHARACTERS for ch in password):
            violations.append("MISSING_SPECIAL")
        if password.lower() in COMMON_WEAK_PASSWORDS:
            violations.append("COMMON_WEAK_PASSWORD")

        score = cls._compute_score(password, violations)
        return PasswordCheckResult(
            valid=len(violations) == 0,
            violations=tuple(violations),
            strength_score=score,
        )

    @staticmethod
    def _compute_score(password: str, violations: list[str]) -> int:
        if "TOO_SHORT" in violations or "COMMON_WEAK_PASSWORD" in violations:
            return 1
        classes = sum(
            [
                any(ch.isupper() for ch in password),
                any(ch.islower() for ch in password),
                any(ch.isdigit() for ch in password),
                any(ch in SPECIAL_CHARACTERS for ch in password),
            ]
        )
        bonus = 1 if len(password) >= 14 and not violations else 0
        return min(5, classes + bonus)
