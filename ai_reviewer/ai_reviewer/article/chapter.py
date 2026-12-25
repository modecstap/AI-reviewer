from dataclasses import dataclass, field

from .chapter_name import ChapterName


@dataclass
class Chapter:
    """One chapter of the article."""

    name: ChapterName
    paragraphs: list[str] = field(default_factory=list)
