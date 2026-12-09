from dataclasses import dataclass

from ai_reviewer.report.writing.strategy import Strategy

from .entities import ReportChapter


@dataclass(frozen=True)
class Report:
    """In-memory document of one review run."""

    chapters: list[ReportChapter]

    def write(self, strategy: Strategy) -> None:
        """
        Hand the document to a write strategy.

        :param strategy: writes this report

        :raises ReportError: when the output cannot be written
        """
        strategy.write(self.chapters)
