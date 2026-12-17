"""``ReviewArticle`` handler: preflight and the review requirement saga."""

import threading
from pathlib import Path

from ai_reviewer.ai_pool.cursor import CursorAgentFactory
from ai_reviewer.errors import ReviewError
from ai_reviewer.messages import Broker, Fact, Requirement
from ai_reviewer.properties import AgentDefinitionID, PropertyCatalog
from ai_reviewer.report.printer import ReportLabels

from .failed_run import FailedRunDir
from .facts import (
    AgentFailed,
    AgentSucceeded,
    ArticlePrepared,
    ReviewCompleted,
    ReviewFailed,
)
from .requirements import (
    AcceptAgentOutputs,
    BuildReport,
    LaunchAgents,
    PrepareArticle,
    PrintReport,
    ReviewArticle,
    WriteReportJson,
)


class Coordinator:
    """
    Runs preflight and sequences prepare, launch, and report requirements.

    Observes agent facts to unblock ``handle``; publishes success and failure.
    """

    def __init__(
        self,
        broker: Broker,
        catalog: PropertyCatalog,
        factory: CursorAgentFactory,
        labels: ReportLabels,
    ) -> None:
        """
        Bind broker, catalog, factory, and print labels for one review.

        :param broker: in-process message broker
        :param catalog: property catalog for preflight and property ids
        :param factory: Cursor agent factory for API key preflight
        :param labels: report print labels for preflight name read
        """
        self._broker = broker
        self._catalog = catalog
        self._factory = factory
        self._labels = labels
        self._state_lock = threading.Lock()
        self._run_dir: Path | None = None
        self._remaining: set[AgentDefinitionID] = set()
        self._failed: list[AgentFailed] = []
        self._article_prepared = threading.Event()
        self._agents_done = threading.Event()

    def handle(self, message: Requirement) -> None:
        """
        Preflight and run prepare through print for ``message``.

        :param message: must be ``ReviewArticle``

        :raises ReviewError: on catalog, API key, or pipeline step failure
        :raises TypeError: when ``message`` is not ``ReviewArticle``
        """
        if not isinstance(message, ReviewArticle):
            raise TypeError(f"expected ReviewArticle, got {type(message).__name__}")
        self._reset_wait_state()
        try:
            property_ids = self._preflight()
            self._prepare(message.article, message.output_dir)
            self._launch(property_ids)
            self._finish(property_ids)
        except Exception as error:
            self._fail(error)
        assert self._run_dir is not None
        self._broker.publish(ReviewCompleted(self._run_dir))

    def receive(self, message: Fact) -> None:
        """
        Track facts that unblock ``handle``; do not publish requirements.

        :param message: pipeline fact from the broker
        """
        if isinstance(message, ArticlePrepared):
            self._run_dir = message.run_dir
            self._article_prepared.set()
            return
        if isinstance(message, AgentSucceeded):
            self._record_agent_done(message.property_id)
            return
        if isinstance(message, AgentFailed):
            self._record_agent_done(message.property_id)
            with self._state_lock:
                self._failed.append(message)

    def _reset_wait_state(self) -> None:
        self._run_dir = None
        with self._state_lock:
            self._remaining = set()
            self._failed = []
        self._article_prepared = threading.Event()
        self._agents_done = threading.Event()

    def _preflight(self) -> tuple[AgentDefinitionID, ...]:
        self._catalog.names(self._labels.language)
        self._factory.check()
        return tuple(agent.id for agent in self._catalog.agents())

    def _prepare(self, article: Path, output_dir: Path) -> None:
        self._broker.publish(PrepareArticle(article, output_dir))
        self._article_prepared.wait()

    def _launch(self, property_ids: tuple[AgentDefinitionID, ...]) -> None:
        assert self._run_dir is not None
        with self._state_lock:
            self._remaining = set(property_ids)
        self._broker.publish(LaunchAgents(self._run_dir, property_ids))
        self._agents_done.wait()

    def _finish(self, property_ids: tuple[AgentDefinitionID, ...]) -> None:
        assert self._run_dir is not None
        with self._state_lock:
            failures = tuple(self._failed)
        self._broker.publish(
            AcceptAgentOutputs(self._run_dir, property_ids, failures)
        )
        self._broker.publish(BuildReport(self._run_dir))
        self._broker.publish(WriteReportJson(self._run_dir))
        self._broker.publish(PrintReport(self._run_dir))

    def _fail(self, error: Exception) -> None:
        FailedRunDir.release(error, self._run_dir)
        self._broker.publish(
            ReviewFailed(reason=str(error), run_dir=self._run_dir)
        )
        if isinstance(error, ReviewError):
            raise error
        raise ReviewError(str(error)) from error

    def _record_agent_done(self, property_id: AgentDefinitionID) -> None:
        with self._state_lock:
            self._remaining.discard(property_id)
            if not self._remaining:
                self._agents_done.set()