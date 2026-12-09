import dataclasses
import logging
import uuid
from pathlib import Path

from cursor_sdk import (
    Agent,
    AgentOptions,
    CursorAgentError,
    CursorClient,
)

from ai_reviewer.properties import AgentDefinitionID

from ..agent import AgentPrepareError, AgentRunError

logger = logging.getLogger(__name__)


class CursorAgent:
    """Runs one review prompt through a dedicated Cursor bridge."""

    def __init__(
        self,
        agent_id: AgentDefinitionID,
        context: str,
        options: AgentOptions,
    ) -> None:
        """
        Set up the agent.

        :param agent_id: property id of the agent
        :param context: review prompt text
        :param options: Cursor options except per-run ``agent_id``
        """
        self.id = agent_id
        self.context = context
        self.working_dir = Path(options.local.cwd)
        self._options = options

    def run(self) -> None:
        """
        Launch the bridge, run the prompt, and close the bridge.

        :raises AgentPrepareError: when the Cursor bridge cannot start
        :raises AgentRunError: when the prompt fails or the run does not finish
        """
        try:
            bridge = CursorClient.launch_bridge(workspace=str(self.working_dir))
        except (CursorAgentError, OSError) as error:
            raise AgentPrepareError(
                f"cannot launch Cursor bridge: {error}"
            ) from error
        with bridge as client:
            cursor_agent_id = f"agent-{uuid.uuid4()}"
            options = dataclasses.replace(
                self._options, agent_id=cursor_agent_id
            )
            logger.info(
                "agent %s starting, agent_id=%s", self.id, cursor_agent_id
            )
            try:
                result = Agent.prompt(self.context, options, client=client)
            except CursorAgentError as error:
                logger.warning(
                    "agent %s (agent_id=%s) raised %s, request_id=%s",
                    self.id,
                    cursor_agent_id,
                    error,
                    error.request_id,
                )
                raise AgentRunError(
                    f"prompt failed: {type(error).__name__}: {error}"
                ) from error
            logger.info(
                "agent %s done, agent_id=%s, run_id=%s, status=%s",
                self.id,
                cursor_agent_id,
                result.id,
                result.status,
            )
            if result.status != "finished":
                raise AgentRunError(f"run status: {result.status}")