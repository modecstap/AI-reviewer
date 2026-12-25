import threading
from dataclasses import dataclass

import pytest

from ai_reviewer.messages import (
    DuplicateHandlerError,
    Fact,
    InMemoryBroker,
    Message,
    Requirement,
    UnhandledRequirementError,
    UnknownMessageError,
)


@dataclass(frozen=True)
class Ping(Requirement):
    """Test requirement."""

    value: int


@dataclass(frozen=True)
class Pong(Fact):
    """Test fact."""

    value: int


@dataclass(frozen=True)
class BareMessage(Message):
    """Message that is neither requirement nor fact."""


class RecordingHandler:
    """Stores the last handled requirement."""

    def __init__(self) -> None:
        """Create an empty handler."""
        self.last: Ping | None = None

    def handle(self, message: Requirement) -> None:
        """Record ``message`` when it is a ``Ping``."""
        assert isinstance(message, Ping)
        self.last = message


class RecordingSubscriber:
    """Appends each received fact value."""

    def __init__(self) -> None:
        """Create an empty subscriber."""
        self.values: list[int] = []
        self._lock = threading.Lock()

    def receive(self, message: Fact) -> None:
        """Record ``message`` when it is a ``Pong``."""
        assert isinstance(message, Pong)
        with self._lock:
            self.values.append(message.value)


def test_register_duplicate_handler_raises():
    broker = InMemoryBroker()
    handler = RecordingHandler()
    broker.register(Ping, handler)
    with pytest.raises(DuplicateHandlerError):
        broker.register(Ping, handler)


def test_publish_requirement_without_handler_raises():
    broker = InMemoryBroker()
    with pytest.raises(UnhandledRequirementError):
        broker.publish(Ping(1))


def test_publish_fact_with_no_subscribers_is_no_op():
    broker = InMemoryBroker()
    broker.publish(Pong(1))


def test_publish_fact_notifies_all_subscribers():
    broker = InMemoryBroker()
    first = RecordingSubscriber()
    second = RecordingSubscriber()
    broker.subscribe(Pong, first)
    broker.subscribe(Pong, second)
    broker.publish(Pong(7))
    assert first.values == [7]
    assert second.values == [7]


def test_requirement_dispatched_to_registered_handler():
    broker = InMemoryBroker()
    handler = RecordingHandler()
    broker.register(Ping, handler)
    broker.publish(Ping(3))
    assert handler.last == Ping(3)


def test_unknown_message_raises():
    broker = InMemoryBroker()
    with pytest.raises(UnknownMessageError):
        broker.publish(BareMessage())


def test_concurrent_fact_publish_delivers_both():
    broker = InMemoryBroker()
    subscriber = RecordingSubscriber()
    broker.subscribe(Pong, subscriber)
    barrier = threading.Barrier(2)

    def publish_value(value: int) -> None:
        barrier.wait(timeout=5)
        broker.publish(Pong(value))

    threads = [
        threading.Thread(target=publish_value, args=(1,)),
        threading.Thread(target=publish_value, args=(2,)),
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=5)
        assert not thread.is_alive()

    assert sorted(subscriber.values) == [1, 2]