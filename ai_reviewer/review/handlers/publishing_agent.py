"""Wraps a review agent so pool runs publish agent facts."""

from pathlib import Path

from ai_reviewer.ai_pool import AgentPrepareError, AgentRunError
from ai_reviewer.ai_pool.agent import Agent
from ai_reviewer.messages import Broker
from ai_reviewer.properties import AgentDefinitionID

from ..facts import AgentFailed, AgentStarted, AgentSucceeded


class PublishingAgent:
    """Publishes agent lifecycle facts around an inner agent ``run``."""

    def __init__(self, broker: Broker, agent: Agent) -> None:
        """
        Set up the wrapper.

        :param broker: broker used to publish facts
        :param agent: agent whose ``run`` is wrapped
        """
        self._broker = broker
        self._agent = agent

    @property
    def id(self) -> AgentDefinitionID:
        """Property id of the wrapped agent."""
        return self._agent.id

    @property
    def context(self) -> str:
        """Review prompt of the wrapped agent."""
        return self._agent.context

    @property
    def working_dir(self) -> Path:
        """Workspace path of the wrapped agent."""
        return self._agent.working_dir

    def run(self) -> None:
        """
        Publish start, run the inner agent, publish success or failure.

        :raises AgentPrepareError: when the inner agent cannot start
        :raises AgentRunError: when the inner agent run fails
        """
        run_dir = self._agent.working_dir
        self._broker.publish(
            AgentStarted(property_id=self.id, run_dir=run_dir)
        )
        try:
            self._agent.run()
        except (AgentPrepareError, AgentRunError) as error:
            self._broker.publish(
                AgentFailed(
                    property_id=self.id,
                    run_dir=run_dir,
                    reason=str(error),
                    cursor_agent_id=getattr(
                        self._agent, "cursor_agent_id", None
                    ),
                    request_id=getattr(self._agent, "request_id", None),
                    run_id=getattr(self._agent, "run_id", None),
                    status=getattr(self._agent, "status", None),
                )
            )
            raise
        self._broker.publish(
            AgentSucceeded(
                property_id=self.id,
                run_dir=run_dir,
                cursor_agent_id=getattr(self._agent, "cursor_agent_id", None),
                request_id=getattr(self._agent, "request_id", None),
                run_id=getattr(self._agent, "run_id", None),
                status=getattr(self._agent, "status", None),
            )
        )