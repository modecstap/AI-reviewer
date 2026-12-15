from typing import Protocol

from .message import Fact, Message, Requirement


class RequirementHandler(Protocol):
    """Handles one kind of requirement."""

    def handle(self, message: Requirement) -> None:
        """
        Run the work for ``message``.

        :param message: the requirement instance to handle
        """
        ...


class FactSubscriber(Protocol):
    """Observes one kind of fact."""

    def receive(self, message: Fact) -> None:
        """
        React to ``message``.

        :param message: the fact instance that was published
        """
        ...


class Broker(Protocol):
    """Publishes messages to handlers and fact subscribers."""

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
        ...

    def subscribe(self, fact_type: type[Fact], subscriber: FactSubscriber) -> None:
        """
        Add ``subscriber`` for ``fact_type``.

        :param fact_type: concrete fact class
        :param subscriber: object whose ``receive`` observes the fact
        """
        ...

    def publish(self, message: Message) -> None:
        """
        Deliver ``message`` to its handler or subscribers.

        :param message: requirement or fact to publish

        :raises UnhandledRequirementError: when a requirement has no handler
        :raises UnknownMessageError: when the message is not a requirement or fact
        """
        ...