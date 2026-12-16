from dataclasses import dataclass


@dataclass(frozen=True)
class User:
    """Caller identity from an unverified Bearer JWT payload."""

    id: str
    name: str