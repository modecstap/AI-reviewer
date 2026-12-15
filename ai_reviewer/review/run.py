from pathlib import Path

from cursor_sdk import ModelParameterValue, ModelSelection

from ai_reviewer.ai_pool.cursor import CursorAgentFactory
from ai_reviewer.messages import InMemoryBroker
from ai_reviewer.properties import PropertyCatalog

from .coordinator import Coordinator
from .facts import (
    AgentFailed,
    AgentOutputsAccepted,
    AgentStarted,
    AgentSucceeded,
    ArticlePrepared,
    ReportJsonWritten,
    ReportPrintFinished,
    ReportPrintStarted,
    ReviewCompleted,
    ReviewFailed,
)
from .handlers import (
    AssembleAndWriteReportHandler,
    LaunchAgentsHandler,
    PrepareArticleHandler,
)
from .outcome import ReviewOutcome
from .requirements import (
    AssembleAndWriteReport,
    LaunchAgents,
    PrepareArticle,
    ReviewArticle,
)
from .run_log import RunLog

MODEL = ModelSelection(
    id="grok-4.6",
    params=(ModelParameterValue(id="fast", value="false"),),
)
PROPERTIES_DIR = Path("properties")


class ReviewRun:
    """Wires the in-process review message graph for one CLI session."""

    def __init__(self) -> None:
        """Build catalog, broker, coordinator, handlers, and subscribers."""
        catalog = PropertyCatalog(PROPERTIES_DIR)
        factory = CursorAgentFactory(MODEL)
        broker = InMemoryBroker()
        coordinator = Coordinator(broker, catalog, factory)
        prepare = PrepareArticleHandler(broker)
        launch = LaunchAgentsHandler(broker, factory, catalog)
        assemble = AssembleAndWriteReportHandler(broker, catalog)
        run_log = RunLog()
        outcome = ReviewOutcome()

        broker.register(ReviewArticle, coordinator)
        broker.register(PrepareArticle, prepare)
        broker.register(LaunchAgents, launch)
        broker.register(AssembleAndWriteReport, assemble)

        for fact_type in (
            ArticlePrepared,
            AgentStarted,
            AgentSucceeded,
            AgentFailed,
            AgentOutputsAccepted,
            ReportJsonWritten,
            ReportPrintStarted,
            ReportPrintFinished,
            ReviewCompleted,
            ReviewFailed,
        ):
            broker.subscribe(fact_type, run_log)

        for fact_type in (
            ArticlePrepared,
            AgentSucceeded,
            AgentFailed,
            ReviewCompleted,
        ):
            broker.subscribe(fact_type, coordinator)

        broker.subscribe(ReviewCompleted, outcome)

        self._broker = broker
        self._outcome = outcome

    @property
    def broker(self) -> InMemoryBroker:
        """
        Message broker for publishing requirements and observing facts.

        :return: in-memory broker wired for one review
        """
        return self._broker

    @property
    def outcome(self) -> ReviewOutcome:
        """
        Successful run dir path after ``ReviewCompleted``.

        :return: outcome subscriber updated by the broker
        """
        return self._outcome