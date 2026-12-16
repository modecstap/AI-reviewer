from dataclasses import dataclass


@dataclass(frozen=True)
class User:
    """
    Confirmed caller identity for review ownership and run directories.

    Values come from the stored user row after a verified access JWT, not
    from unchecked JWT claims.
    """

    id: str
    name: str