from dataclasses import dataclass


@dataclass(frozen=True)
class ClaimTypeID:
    """Claim type number as in ``reference.md`` and claim JSON."""

    value: str

    def __str__(self) -> str:
        return self.value

    def __repr__(self) -> str:
        return repr(self.value)