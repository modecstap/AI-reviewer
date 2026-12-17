"""In-memory report holder between build, json, and print steps."""

from ai_reviewer.errors import ReviewError
from ai_reviewer.report import Report


class BuiltReport:
    """Stores the report built for one run before it is written."""

    def __init__(self) -> None:
        """Create an empty holder."""
        self._report: Report | None = None

    def store(self, report: Report) -> None:
        """
        Remember the built report.

        :param report: in-memory report for the run
        """
        self._report = report

    def report(self) -> Report:
        """
        Return the stored report.

        :raises ReviewError: when ``store`` was not called

        :return: the built report
        """
        if self._report is None:
            raise ReviewError("report was not built")
        return self._report