import dataclasses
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
        self.cursor_agent_id: str | None = None
        self.request_id: str | None = None
        self.run_id: str | None = None
        self.status: str | None = None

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
            self.cursor_agent_id = f"agent-{uuid.uuid4()}"
            options = dataclasses.replace(
                self._options, agent_id=self.cursor_agent_id
            )
            try:
                result = Agent.prompt(self.context, options, client=client)
            except CursorAgentError as error:
                self.request_id = error.request_id
                raise AgentRunError(
                    f"prompt failed: {type(error).__name__}: {error}"
                ) from error
            self.run_id = result.id
            self.status = result.status
            if result.status != "finished":
                raise AgentRunError(f"run status: {result.status}")