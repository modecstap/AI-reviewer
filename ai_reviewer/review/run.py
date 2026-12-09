import logging
from pathlib import Path

from cursor_sdk import ModelParameterValue, ModelSelection

from ai_reviewer.ai_pool import AIPool, AgentStatus, NoAgentsError
from ai_reviewer.ai_pool.cursor import CursorAgentFactory
from ai_reviewer.brief import PromptBuilder, PropertyDocsError, PropertyFile
from ai_reviewer.properties import PropertyCatalog
from ai_reviewer.report import ReportBuilder
from ai_reviewer.report.printer import RUSSIAN_LABELS, ReportLabels, ReportPrinter
from ai_reviewer.run_dir import (
    PrintedReport,
    RunDirReader,
    RunDirs,
    RunDirWriter,
)
MODEL = ModelSelection(
    id="composer-2.5",
    params=(ModelParameterValue(id="fast", value="false"),),
)
PROPERTIES_DIR = Path("properties")
logger = logging.getLogger(__name__)


class ReviewRun:
    """One full article review: catalog, agents, report, and printed files."""

    def __init__(self) -> None:
        """Set up collaborators used across review steps."""
        self._catalog = PropertyCatalog(PROPERTIES_DIR)
        self._agent_factory = CursorAgentFactory(MODEL)
        self._run_dirs = RunDirs()
        self._prompt_builder = PromptBuilder()
        self._property_file = PropertyFile()
        self._run_dir_reader = RunDirReader()
        self._report_builder = ReportBuilder()
        self._run_dir_writer = RunDirWriter()
        self._report_printer = ReportPrinter()

    def run(self, text: str, output_dir: Path) -> Path:
        """
        Run the agents of every catalog property and print their report.

        :param text: marked-up article text
        :param output_dir: dir of numbered run dirs

        :raises PropertyCatalogError: when the property catalog or its
            translation cannot be read
        :raises PoolStartError: when the agents cannot start
        :raises PropertyDocsError: when every property's docs cannot be read
        :raises MissingApiKeyError: when ``CURSOR_API_KEY`` is not set
        :raises ReportError: when the report cannot be built or printed
        :raises RunDirReadError: when a run dir file cannot be read
        :raises RunDirWriteError: when a run dir file cannot be written

        :return: the new run dir
        """
        # Read the translation before the agents run: a broken one fails fast.
        labels = RUSSIAN_LABELS.with_names(
            self._catalog.names(RUSSIAN_LABELS.language)
        )
        run_dir = self.run_agents(self._catalog, text, output_dir)
        self._write_report(run_dir)
        self._print_report(run_dir, labels)
        return run_dir

    def run_agents(
        self, catalog: PropertyCatalog, text: str, output_dir: Path
    ) -> Path:
        """
        Run the agent of every catalog property on the article.

        :param catalog: property catalog
        :param text: marked-up article text
        :param output_dir: dir of numbered run dirs

        :raises PropertyDocsError: when every property's docs cannot be read
        :raises MissingApiKeyError: when ``CURSOR_API_KEY`` is not set
        :raises PoolStartError: when no agents can run

        :return: the new run dir
        """
        self._agent_factory.check()
        run_dir = self._run_dirs.create(output_dir, text)
        prompts, first_docs_error = self._collect_prompts(catalog, run_dir)
        if not prompts:
            self._run_dirs.remove(run_dir)
            if first_docs_error is not None:
                raise first_docs_error
            raise NoAgentsError("no agents registered")
        launched, statuses = self._execute_agents(prompts, run_dir)
        self._accept_agent_outputs(run_dir, launched, statuses)
        return run_dir

    def _collect_prompts(
        self,
        catalog: PropertyCatalog,
        run_dir: Path,
    ) -> tuple[dict[str, str], PropertyDocsError | None]:
        """
        Build review prompts for every catalog property that has readable docs.

        :param catalog: property catalog
        :param run_dir: new run dir

        :return: prompts by property id and the first docs error, if any
        """
        prompts: dict[str, str] = {}
        first_docs_error: PropertyDocsError | None = None
        for definition in catalog.agents():
            try:
                prompts[definition.id] = self._prompt_builder.build(
                    definition,
                    self._run_dirs.article_file(run_dir),
                    self._run_dirs.property_file(run_dir, definition.id),
                )
            except PropertyDocsError as error:
                logger.warning("agent %s failed: %s", definition.id, error)
                if first_docs_error is None:
                    first_docs_error = error
        return prompts, first_docs_error

    def _execute_agents(
        self,
        prompts: dict[str, str],
        run_dir: Path,
    ) -> tuple[list[str], dict[str, AgentStatus]]:
        """
        Start every prepared agent and wait for the pool to finish.

        :param prompts: review prompts by property id
        :param run_dir: run dir passed to each agent

        :return: launched property ids and per-agent statuses
        """
        pool = AIPool()
        launched: list[str] = []
        for agent_id, prompt in prompts.items():
            pool.add_agent(
                self._agent_factory.create(agent_id, prompt, run_dir)
            )
            launched.append(agent_id)
        return launched, pool.execute().statuses

    def _accept_agent_outputs(
        self,
        run_dir: Path,
        launched: list[str],
        statuses: dict[str, AgentStatus],
    ) -> None:
        """
        Keep property files only for agents that succeeded and passed checks.

        :param run_dir: run dir with agent output files
        :param launched: property ids that were started
        :param statuses: per-agent run statuses from the pool
        """
        for agent_id in launched:
            path = self._run_dirs.property_file(run_dir, agent_id)
            status = statuses[agent_id]
            if not status.ok:
                self._property_file.remove(path)
                continue
            reason = self._property_file.check(path)
            if reason is not None:
                logger.warning("agent %s failed: %s", agent_id, reason)
                self._property_file.remove(path)

    def _write_report(self, run_dir: Path) -> None:
        """
        Build ``report.json`` from the property files of the run dir.

        :param run_dir: run dir ``<output_dir>/<N>/``

        :raises RunDirReadError: when the run dir cannot be read
        :raises RunDirWriteError: when ``report.json`` cannot be written
        """
        chapters = self._report_builder.build(
            self._run_dir_reader.read_article(run_dir),
            self._run_dir_reader.read_claims(run_dir),
        )
        self._run_dir_writer.write_report(run_dir, chapters)

    def _print_report(self, run_dir: Path, labels: ReportLabels) -> None:
        """
        Print ``report.json`` of the run dir as HTML, CSS and PDF files.

        :param run_dir: run dir ``<output_dir>/<N>/``
        :param labels: labels of the report language with catalog names

        :raises RunDirReadError: when the run dir files cannot be read
        :raises ReportError: when the report is invalid or cannot be printed
        :raises RunDirWriteError: when a printed file cannot be written
        """
        chapters = self._run_dir_reader.read_report(run_dir)
        html = self._report_printer.html(chapters, labels)
        css = self._report_printer.css()
        printed = PrintedReport(html, css, self._report_printer.pdf(html, css))
        self._run_dir_writer.write_printed(run_dir, printed)