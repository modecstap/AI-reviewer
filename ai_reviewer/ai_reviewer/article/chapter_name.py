from dataclasses import dataclass


@dataclass(frozen=True)
class ChapterName:
    """Chapter identifier in the article."""

    value: str

    def __str__(self) -> str:
        return self.value

    def __repr__(self) -> str:
        return repr(self.value)