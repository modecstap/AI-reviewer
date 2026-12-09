from dataclasses import dataclass

from ai_reviewer.properties import AgentDefinitionID

from .status import AgentStatus


@dataclass(frozen=True)
class PoolResult:
    """Status of every agent by id from one ``execute``."""

    statuses: dict[AgentDefinitionID, AgentStatus]