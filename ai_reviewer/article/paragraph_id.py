from dataclasses import dataclass


@dataclass(frozen=True)
class ParagraphID:
    """Paragraph number within its chapter."""

    value: int

    def __str__(self) -> str:
        return str(self.value)

    def __repr__(self) -> str:
        return repr(self.value)