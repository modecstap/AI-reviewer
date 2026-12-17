"""``ReviewArticle`` handler: preflight and the three-step requirement saga."""

import threading
from pathlib import Path

from ai_reviewer.ai_pool.cursor import CursorAgentFactory
from ai_reviewer.errors import ReviewError
from ai_reviewer.messages import Broker, Fact, Requirement
from ai_reviewer.properties import AgentDefinitionID, PropertyCatalog
from ai_reviewer.report.printer import RUSSIAN_LABELS

from .facts import (
    AgentFailed,
    AgentSucceeded,
    ArticlePrepared,
    ReviewCompleted,
    ReviewFailed,
)
from .requirements import (
    AssembleAndWriteReport,
    LaunchAgents,
    PrepareArticle,
    ReviewArticle,
)


class Coordinator:
    """
    Runs preflight and sequences prepare, launch, and assemble requirements.

    Observes agent and completion facts to unblock ``handle``; it does not
    publish the next pipeline requirement from ``receive``.
    """

    def __init__(
        self,
        broker: Broker,
        catalog: PropertyCatalog,
        factory: CursorAgentFactory,
    ) -> None:
        """
        Bind broker, catalog, and agent factory for one review graph.

        :param broker: in-process message broker
        :param catalog: property catalog for preflight and property ids
        :param factory: Cursor agent factory for API key preflight
        """
        self._broker = broker
        self._catalog = catalog
        self._factory = factory
        self._state_lock = threading.Lock()
        self._run_dir: Path | None = None
        self._remaining: set[AgentDefinitionID] = set()
        self._failed: list[AgentDefinitionID] = []
        self._article_prepared = threading.Event()
        self._agents_done = threading.Event()
        self._review_completed = threading.Event()

    def handle(self, message: Requirement) -> None:
        """
        Preflight and run prepare → launch → assemble for ``message``.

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
            self._assemble(property_ids)
        except ReviewError as error:
            self._broker.publish(
                ReviewFailed(reason=str(error), run_dir=self._run_dir)
            )
            raise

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
                self._failed.append(message.property_id)
            return
        if isinstance(message, ReviewCompleted):
            self._review_completed.set()

    def _reset_wait_state(self) -> None:
        self._run_dir = None
        with self._state_lock:
            self._remaining = set()
            self._failed = []
        self._article_prepared = threading.Event()
        self._agents_done = threading.Event()
        self._review_completed = threading.Event()

    def _preflight(self) -> tuple[AgentDefinitionID, ...]:
        self._catalog.names(RUSSIAN_LABELS.language)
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

    def _assemble(self, property_ids: tuple[AgentDefinitionID, ...]) -> None:
        assert self._run_dir is not None
        with self._state_lock:
            failed = tuple(self._failed)
        self._broker.publish(
            AssembleAndWriteReport(self._run_dir, property_ids, failed)
        )
        self._review_completed.wait()

    def _record_agent_done(self, property_id: AgentDefinitionID) -> None:
        with self._state_lock:
            self._remaining.discard(property_id)
            if not self._remaining:
                self._agents_done.set()