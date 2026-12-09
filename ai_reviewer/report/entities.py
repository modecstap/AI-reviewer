from dataclasses import dataclass, field

from ai_reviewer.article import ChapterName, ParagraphID
from ai_reviewer.claims import Claim
from ai_reviewer.properties import AgentDefinitionID


@dataclass(frozen=True)
class ReportParagraph:
    """A paragraph with its text and its claims by property id."""

    number: ParagraphID
    text: str
    claims: dict[AgentDefinitionID, list[Claim]] = field(default_factory=dict)


@dataclass(frozen=True)
class ReportChapter:
    """A chapter with its paragraphs that have claims."""

    name: ChapterName
    paragraphs: list[ReportParagraph] = field(default_factory=list)
