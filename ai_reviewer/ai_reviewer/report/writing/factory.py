from pathlib import Path

from ai_reviewer.report.printer import ReportLabels, ReportPrinter
from ai_reviewer.run_dir import REPORT_FILE

from .json_strategy import JsonStrategy
from .printed_strategy import PrintedStrategy
from .strategy import Strategy


class WriteStrategyFactory:
    """Builds write strategies for ``report.json`` and the printed files."""

    def json(self, run_dir: Path) -> Strategy:
        """
        Build a strategy that writes ``report.json``.

        :param run_dir: run dir ``<output_dir>/<N>/``

        :return: strategy for the JSON file
        """
        return JsonStrategy(run_dir / REPORT_FILE)

    def printed(
        self,
        printer: ReportPrinter,
        labels: ReportLabels,
        run_dir: Path,
    ) -> Strategy:
        """
        Build a strategy that writes HTML, CSS and PDF.

        :param printer: renders chapters to HTML, CSS and PDF
        :param labels: labels of the report language with catalog names
        :param run_dir: run dir ``<output_dir>/<N>/``

        :return: strategy for the three printed files
        """
        return PrintedStrategy(printer, labels, run_dir)