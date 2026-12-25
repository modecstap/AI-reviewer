from dataclasses import dataclass
from pathlib import Path

from .agent_definition_id import AgentDefinitionID


@dataclass(frozen=True)
class AgentDefinition:
    """Id and prompt files of the review agent of one property."""

    id: AgentDefinitionID
    io_structure: Path
    instruction: Path
    reference: Path
