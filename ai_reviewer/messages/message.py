from abc import ABC


class Message(ABC):
    """Base type for in-process pipeline messages."""


class Requirement(Message, ABC):
    """Work the pipeline must perform; handled by exactly one handler."""


class Fact(Message, ABC):
    """Something that already happened; delivered to subscribers."""