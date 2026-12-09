from pathlib import Path
from typing import Protocol

from ai_reviewer.properties import AgentDefinitionID


class AgentPrepareError(Exception):
    """The agent backend or workspace cannot start."""


class AgentRunError(Exception):
    """The agent run failed; the message is the reason."""


class Agent(Protocol):
    """Review agent with a ready prompt and its own workspace."""

    id: AgentDefinitionID
    context: str
    working_dir: Path

    def run(self) -> None:
        """
        Prepare the backend and run ``context`` in ``working_dir``.

        :raises AgentPrepareError: when the backend or workspace cannot start
        :raises AgentRunError: when the prompt fails or the run does not finish
        """
        ...