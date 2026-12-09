import logging
from pathlib import Path

from cursor_sdk import ModelParameterValue, ModelSelection

from ai_reviewer.ai_pool import AIPool, AgentStatus, NoAgentsError
from ai_reviewer.ai_pool.cursor import CursorAgentFactory
from ai_reviewer.brief import PromptBuilder, PropertyDocsError
from ai_reviewer.properties import AgentDefinitionID, PropertyCatalog
from ai_reviewer.report import ReportFactory, WriteStrategyFactory
from ai_reviewer.report.printer import RUSSIAN_LABELS, ReportLabels, ReportPrinter
from ai_reviewer.run_dir import RunDir, RunDirs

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
        self._report_factory = ReportFactory()
        self._write_strategy_factory = WriteStrategyFactory()
        self._report_printer = ReportPrinter()

    def run(self, text: str, output_dir: Path) -> RunDir:
        """
        Run the agents of every catalog property and print their report.

        :param text: marked-up article text
        :param output_dir: dir of numbered run dirs

        :raises PropertyCatalogError: when the property catalog or its
            translation cannot be read
        :raises PoolStartError: when the agents cannot start
        :raises PropertyDocsError: when every property's docs cannot be read
        :raises MissingApiKeyError: when ``CURSOR_API_KEY`` is not set
        :raises ReportError: when the report cannot be built, written or
            printed
        :raises RunDirReadError: when a run dir file cannot be read
        :raises RunDirWriteError: when a run dir file cannot be written

        :return: the new run dir
        """
        # Read the translation before the agents run: a broken one fails fast.
        labels = RUSSIAN_LABELS.with_names(
            self._catalog.names(RUSSIAN_LABELS.language)
        )
        run_dir = self.run_agents(self._catalog, text, output_dir)
        report = self._report_factory.from_claims(
            run_dir.read_article(), run_dir.read_claims()
        )
        strategies = self._write_strategy_factory
        report.write(strategies.json(run_dir.path))
        report.write(strategies.printed(
            self._report_printer, labels, run_dir.path
        ))
        return run_dir

    def run_agents(
        self, catalog: PropertyCatalog, text: str, output_dir: Path
    ) -> RunDir:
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
            run_dir.remove()
            if first_docs_error is not None:
                raise first_docs_error
            raise NoAgentsError("no agents registered")
        launched, statuses = self._execute_agents(prompts, run_dir)
        run_dir.accept_agent_outputs(launched, statuses)
        return run_dir

    def _collect_prompts(
        self,
        catalog: PropertyCatalog,
        run_dir: RunDir,
    ) -> tuple[dict[AgentDefinitionID, str], PropertyDocsError | None]:
        """
        Build review prompts for every catalog property that has readable docs.

        :param catalog: property catalog
        :param run_dir: new run dir

        :return: prompts by property id and the first docs error, if any
        """
        prompts: dict[AgentDefinitionID, str] = {}
        first_docs_error: PropertyDocsError | None = None
        for definition in catalog.agents():
            try:
                prompts[definition.id] = self._prompt_builder.build(
                    definition, run_dir
                )
            except PropertyDocsError as error:
                logger.warning("agent %s failed: %s", definition.id, error)
                if first_docs_error is None:
                    first_docs_error = error
        return prompts, first_docs_error

    def _execute_agents(
        self,
        prompts: dict[AgentDefinitionID, str],
        run_dir: RunDir,
    ) -> tuple[list[AgentDefinitionID], dict[AgentDefinitionID, AgentStatus]]:
        """
        Start every prepared agent and wait for the pool to finish.

        :param prompts: review prompts by property id
        :param run_dir: run dir passed to each agent

        :return: launched property ids and per-agent statuses
        """
        pool = AIPool()
        launched: list[AgentDefinitionID] = []
        for agent_id, prompt in prompts.items():
            pool.add_agent(
                self._agent_factory.create(
                    agent_id, prompt, run_dir.path
                )
            )
            launched.append(agent_id)
        return launched, pool.execute().statuses