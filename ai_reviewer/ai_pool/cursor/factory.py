import os
from pathlib import Path

from cursor_sdk import AgentOptions, LocalAgentOptions, ModelSelection

from ai_reviewer.properties import AgentDefinitionID

from ..errors import PoolStartError
from .agent import CursorAgent


class MissingApiKeyError(PoolStartError):
    """``CURSOR_API_KEY`` is unset or blank."""


class CursorAgentFactory:
    """Builds Cursor agents that own their bridge lifecycle."""

    def __init__(self, model: ModelSelection) -> None:
        """
        Set up the factory.

        :param model: Cursor model every agent runs on
        """
        self._model = model

    def check(self) -> None:
        """
        Check that the Cursor API key is set; called before the run dir exists.

        :raises MissingApiKeyError: when ``CURSOR_API_KEY`` is unset or blank
        """
        self._api_key()

    def create(
        self,
        agent_id: AgentDefinitionID,
        context: str,
        working_dir: Path,
    ) -> CursorAgent:
        """
        Build a Cursor agent for one property review.

        :param agent_id: property id of the agent
        :param context: review prompt text
        :param working_dir: workspace the agent runs in

        :raises MissingApiKeyError: when ``CURSOR_API_KEY`` is unset or blank

        :return: configured Cursor agent
        """
        options = AgentOptions(
            model=self._model,
            api_key=self._api_key(),
            local=LocalAgentOptions(cwd=str(working_dir)),
        )
        return CursorAgent(agent_id, context, options)

    @staticmethod
    def _api_key() -> str:
        """
        Read the Cursor API key from the environment.

        :raises MissingApiKeyError: when ``CURSOR_API_KEY`` is unset or blank

        :return: the API key
        """
        api_key = os.environ.get("CURSOR_API_KEY", "")
        if not api_key.strip():
            raise MissingApiKeyError("CURSOR_API_KEY is not set")
        return api_key