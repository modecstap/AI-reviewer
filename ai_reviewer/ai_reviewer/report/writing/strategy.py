from typing import Protocol

from ai_reviewer.report.entities import ReportChapter


class Strategy(Protocol):
    """Writes a report document."""

    def write(self, chapters: list[ReportChapter]) -> None:
        """
        Write the report chapters.

        :param chapters: chapters of the report

        :raises ReportError: when the output cannot be written
        """
        ...
