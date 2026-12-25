import hashlib
import secrets
from datetime import datetime, timedelta


class AccountToken:
    """URL-safe account tokens and SHA-256 digests for storage."""

    @classmethod
    def generate(cls) -> tuple[str, str]:
        """
        Create a new confirmation or reset token.

        :return: raw urlsafe token and SHA-256 hex digest for the database
        """
        raw = secrets.token_urlsafe(32)
        return raw, cls.digest(raw)

    @classmethod
    def digest(cls, raw: str) -> str:
        """
        SHA-256 hex digest of a raw urlsafe token.

        :param raw: token string sent to the user

        :return: hex digest stored in the database
        """
        return hashlib.sha256(raw.encode()).hexdigest()

    @classmethod
    def expired(cls, expires_at: datetime | None, now: datetime) -> bool:
        """
        True when the token deadline is missing or not after ``now``.

        :param expires_at: stored expiry, if any
        :param now: aware UTC instant

        :return: whether the token must be treated as expired
        """
        return expires_at is None or expires_at <= now

    @classmethod
    def confirmation_deadline(cls, now: datetime) -> datetime:
        """
        Expiry for a confirmation token.

        :param now: aware UTC instant

        :return: expiry twenty-four hours after ``now``
        """
        return now + timedelta(hours=24)

    @classmethod
    def reset_deadline(cls, now: datetime) -> datetime:
        """
        Expiry for a password-reset token.

        :param now: aware UTC instant

        :return: expiry one hour after ``now``
        """
        return now + timedelta(hours=1)