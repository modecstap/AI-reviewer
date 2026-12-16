import unicodedata
from dataclasses import dataclass

from .errors import InvalidName


@dataclass(frozen=True)
class DisplayName:
    """Parsed display name spelling and case-insensitive lookup key."""

    name: str
    name_key: str

    @classmethod
    def parse(cls, raw: str) -> DisplayName:
        """
        Validate and parse a display name.

        :param raw: name as submitted (trimmed before length and control checks)

        :raises InvalidName: when empty, too long, or contains controls

        :return: trimmed spelling and casefold key
        """
        trimmed = raw.strip()
        if len(trimmed) < 1 or len(trimmed) > 64:
            raise InvalidName
        for character in trimmed:
            if unicodedata.category(character).startswith("C"):
                raise InvalidName
        return cls(name=trimmed, name_key=trimmed.casefold())