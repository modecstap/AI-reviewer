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
        digest = hashlib.sha256(raw.encode()).hexdigest()
        return raw, digest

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