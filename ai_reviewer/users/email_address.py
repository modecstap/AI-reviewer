import re
from dataclasses import dataclass

from .errors import InvalidEmail

_LOCAL = r"[A-Za-z0-9._%+\-]+"
_LABEL = r"[A-Za-z0-9](?:[A-Za-z0-9\-]*[A-Za-z0-9])?"
_DOMAIN = rf"(?:{_LABEL}\.)+{_LABEL}"
_EMAIL_PATTERN = re.compile(rf"^{_LOCAL}@{_DOMAIN}$")


@dataclass(frozen=True)
class EmailAddress:
    """Parsed email spelling and case-insensitive lookup key."""

    email: str
    email_key: str

    @classmethod
    def parse(cls, raw: str) -> EmailAddress:
        """
        Validate and parse one email address.

        :param raw: address as submitted (not trimmed)

        :raises InvalidEmail: when length, shape, or whitespace is wrong

        :return: stored spelling and casefold key
        """
        if len(raw) < 1 or len(raw) > 254:
            raise InvalidEmail
        if _EMAIL_PATTERN.fullmatch(raw) is None:
            raise InvalidEmail
        return cls(email=raw, email_key=raw.casefold())