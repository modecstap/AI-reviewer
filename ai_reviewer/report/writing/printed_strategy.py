import logging
from pathlib import Path

from ai_reviewer.report.entities import ReportChapter
from ai_reviewer.report.printer import ReportLabels, ReportPrinter

from .output_file import OutputFile

logger = logging.getLogger(__name__)

HTML_FILE = "report.html"
CSS_FILE = "report.css"
PDF_FILE = "report.pdf"


class PrintedStrategy:
    """Writes a report as HTML, CSS and PDF in a run dir."""

    def __init__(
        self,
        printer: ReportPrinter,
        labels: ReportLabels,
        run_dir: Path,
    ) -> None:
        """
        Set the printer, labels and destination directory.

        :param printer: renders chapters to HTML, CSS and PDF
        :param labels: labels of the report language with catalog names
        :param run_dir: directory for the three printed files
        """
        self._printer = printer
        self._labels = labels
        self._run_dir = run_dir
        self._output_file = OutputFile()

    def write(self, chapters: list[ReportChapter]) -> None:
        """
        Print the chapters and write the three files atomically.

        :param chapters: chapters of the report

        :raises ReportError: when the report cannot be printed or a file
            cannot be written
        """
        html = self._printer.html(chapters, self._labels)
        css = self._printer.css()
        logger.info("report.pdf starting, run_dir=%s", self._run_dir)
        pdf = self._printer.pdf(html, css)
        logger.info("report.pdf done, run_dir=%s", self._run_dir)
        self._output_file.write(self._run_dir / HTML_FILE, html)
        self._output_file.write(self._run_dir / CSS_FILE, css)
        self._output_file.write(self._run_dir / PDF_FILE, pdf)
