import threading

from .broker import FactSubscriber, RequirementHandler
from .errors import (
    DuplicateHandlerError,
    UnhandledRequirementError,
    UnknownMessageError,
)
from .message import Fact, Message, Requirement


class InMemoryBroker:
    """Thread-safe in-process broker with one handler per requirement kind."""

    def __init__(self) -> None:
        """Create empty handler and subscriber maps."""
        self._lock = threading.Lock()
        self._handlers: dict[type[Requirement], RequirementHandler] = {}
        self._subscribers: dict[type[Fact], list[FactSubscriber]] = {}

    def register(
        self,
        requirement_type: type[Requirement],
        handler: RequirementHandler,
    ) -> None:
        """
        Bind ``requirement_type`` to ``handler``.

        :param requirement_type: concrete requirement class
        :param handler: object whose ``handle`` runs the work

        :raises DuplicateHandlerError: when a handler is already registered
        """
        with self._lock:
            if requirement_type in self._handlers:
                raise DuplicateHandlerError(requirement_type.__name__)
            self._handlers[requirement_type] = handler

    def subscribe(self, fact_type: type[Fact], subscriber: FactSubscriber) -> None:
        """
        Add ``subscriber`` for ``fact_type``.

        :param fact_type: concrete fact class
        :param subscriber: object whose ``receive`` observes the fact
        """
        with self._lock:
            self._subscribers.setdefault(fact_type, []).append(subscriber)

    def publish(self, message: Message) -> None:
        """
        Deliver ``message`` to its handler or subscribers.

        :param message: requirement or fact to publish

        :raises UnhandledRequirementError: when a requirement has no handler
        :raises UnknownMessageError: when the message is not a requirement or fact
        """
        if isinstance(message, Requirement):
            self._publish_requirement(message)
            return
        if isinstance(message, Fact):
            self._publish_fact(message)
            return
        raise UnknownMessageError(type(message).__name__)

    def _publish_requirement(self, message: Requirement) -> None:
        with self._lock:
            handler = self._handlers.get(type(message))
        if handler is None:
            raise UnhandledRequirementError(type(message).__name__)
        handler.handle(message)

    def _publish_fact(self, message: Fact) -> None:
        with self._lock:
            subscribers = list(self._subscribers.get(type(message), ()))
        for subscriber in subscribers:
            subscriber.receive(message)