import logging
from pathlib import Path

from ai_reviewer.ai_pool import AgentStatus
from ai_reviewer.article import MarkedArticle
from ai_reviewer.claims import Claim
from ai_reviewer.properties import AgentDefinitionID
from ai_reviewer.report import Strategy
from ai_reviewer.report.printer import ReportLabels, ReportPrinter
from ai_reviewer.report.writing import JsonStrategy, PrintedStrategy

from .files import REPORT_FILE
from .layout import RunDirs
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

    def read_article(self) -> MarkedArticle:
        """
        Read ``article.txt`` of this run dir.

        :raises RunDirReadError: when the run dir or ``article.txt`` cannot
            be read

        :return: the article with paragraph texts, chapters in document order
        """
        return self._reader.read_article(self._path)

    def read_claims(self) -> dict[AgentDefinitionID, list[Claim]]:
        """
        Read the claims of every property file; skip broken files.

        :raises RunDirReadError: when the run dir cannot be listed

        :return: claims by property id, files sorted by path
        """
        return self._reader.read_claims(self._path)

    def read_report_text(self) -> str:
        """
        Read ``report.json`` of this run dir as UTF-8 text.

        :raises RunDirReadError: when the file cannot be read

        :return: the file text
        """
        return self._reader.read_report_text(self._path)

    def json_write_strategy(self) -> Strategy:
        """Write strategy for ``report.json`` in this run dir."""
        return JsonStrategy(self._path / REPORT_FILE)

    def printed_write_strategy(
        self, printer: ReportPrinter, labels: ReportLabels
    ) -> Strategy:
        """
        Write strategy for HTML, CSS and PDF in this run dir.

        :param printer: renders chapters to HTML, CSS and PDF
        :param labels: labels of the report language with catalog names

        :return: strategy that writes the three printed files
        """
        return PrintedStrategy(printer, labels, self._path)
