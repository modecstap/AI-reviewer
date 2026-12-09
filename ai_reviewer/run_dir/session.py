import logging
from pathlib import Path

from ai_reviewer.ai_pool import AgentStatus
from ai_reviewer.properties import AgentDefinitionID
from ai_reviewer.report import ReportBuilder
from ai_reviewer.report.printer import ReportLabels, ReportPrinter

from .layout import RunDirs
from .printed_report import PrintedReport
from .property_file import PropertyFile
from .reader import RunDirReader
from .writer import RunDirWriter

logger = logging.getLogger(__name__)


class RunDir:
    """Handle of one review run ``<output_dir>/<N>/``."""

    def __init__(
        self,
        path: Path,
        layout: RunDirs | None = None,
        reader: RunDirReader | None = None,
        writer: RunDirWriter | None = None,
        property_file: PropertyFile | None = None,
    ) -> None:
        """
        Wrap an on-disk run dir.

        :param path: run dir ``<output_dir>/<N>/``
        :param layout: file naming for this run dir; default when omitted
        :param reader: run dir reader; default when omitted
        :param writer: run dir writer; default when omitted
        :param property_file: property output acceptance; default when omitted
        """
        self._path = path
        self._layout = layout or RunDirs()
        self._reader = reader or RunDirReader()
        self._writer = writer or RunDirWriter()
        self._property_file = property_file or PropertyFile()

    @property
    def path(self) -> Path:
        """Filesystem location of the run, for CLI, tests and agent workspace."""
        return self._path

    def remove(self) -> None:
        """Remove the run dir of a failed run; only log if removal fails."""
        self._layout.remove(self._path)

    def article_file(self) -> Path:
        """Path of ``article.txt`` in this run dir."""
        return self._layout.article_file(self._path)

    def property_file(self, property_id: AgentDefinitionID) -> Path:
        """Path of ``<property_id>.json`` in this run dir."""
        return self._layout.property_file(self._path, property_id)

    def accept_agent_outputs(
        self,
        launched: list[AgentDefinitionID],
        statuses: dict[AgentDefinitionID, AgentStatus],
    ) -> None:
        """
        Keep property files only for agents that succeeded and passed checks.

        :param launched: property ids that were started
        :param statuses: per-agent run statuses from the pool
        """
        for agent_id in launched:
            path = self.property_file(agent_id)
            status = statuses[agent_id]
            if not status.ok:
                self._property_file.remove(path)
                continue
            reason = self._property_file.check(path)
            if reason is not None:
                logger.warning("agent %s failed: %s", agent_id, reason)
                self._property_file.remove(path)

    def write_report(self, report_builder: ReportBuilder) -> None:
        """
        Build ``report.json`` from the property files of this run dir.

        :param report_builder: merges article text and claims into chapters

        :raises RunDirReadError: when the run dir cannot be read
        :raises RunDirWriteError: when ``report.json`` cannot be written
        """
        chapters = report_builder.build(
            self._reader.read_article(self._path),
            self._reader.read_claims(self._path),
        )
        self._writer.write_report(self._path, chapters)

    def print_report(
        self, report_printer: ReportPrinter, labels: ReportLabels
    ) -> None:
        """
        Print ``report.json`` as HTML, CSS and PDF in this run dir.

        :param report_printer: renders chapters to HTML, CSS and PDF
        :param labels: labels of the report language with catalog names

        :raises RunDirReadError: when the run dir files cannot be read
        :raises ReportError: when the report is invalid or cannot be printed
        :raises RunDirWriteError: when a printed file cannot be written
        """
        chapters = self._reader.read_report(self._path)
        html = report_printer.html(chapters, labels)
        css = report_printer.css()
        printed = PrintedReport(html, css, report_printer.pdf(html, css))
        self._writer.write_printed(self._path, printed)