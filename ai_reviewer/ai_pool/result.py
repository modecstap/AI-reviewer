from dataclasses import dataclass

from .status import AgentStatus


@dataclass(frozen=True)
class PoolResult:
    """Status of every agent by id from one ``execute``."""

    statuses: dict[str, AgentStatus]