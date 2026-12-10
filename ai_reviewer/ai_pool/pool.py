import logging
from concurrent.futures import ThreadPoolExecutor

from .agent import Agent, AgentPrepareError, AgentRunError
from .errors import NoAgentsError
from .registry import AgentRegistry
from .result import PoolResult
from .status import AgentStatus

logger = logging.getLogger(__name__)


class AIPool:
    """Pool of review agents run together in parallel."""

    def __init__(self, registry: AgentRegistry | None = None) -> None:
        """
        Set up an empty pool.

        :param registry: agent registry; default one when omitted
        """
        self._registry = registry or AgentRegistry()

    def add_agent(self, agent: Agent) -> None:
        """
        Register a review agent.

        :param agent: agent to register

        :raises DuplicateAgentError: when ``agent.id`` is already registered
        """
        self._registry.add(agent)

    def execute(self) -> PoolResult:
        """
        Run every registered agent in parallel.

        A failed agent does not stop the others; its status says why it failed.

        :raises NoAgentsError: when no agents are registered

        :return: status of every agent by id
        """
        agents = self._registry.agents
        if not agents:
            raise NoAgentsError("no agents registered")
        with ThreadPoolExecutor(max_workers=len(agents)) as executor:
            statuses = list(executor.map(self._run, agents))
        ids = [agent.id for agent in agents]
        return PoolResult(dict(zip(ids, statuses)))

    def _run(self, agent: Agent) -> AgentStatus:
        """
        Run one agent and map errors to status.

        :param agent: agent to run

        :return: ok status, or failed status with the reason
        """
        logger.info("agent %s starting", agent.id)
        try:
            agent.run()
        except (AgentPrepareError, AgentRunError) as error:
            logger.warning("agent %s failed: %s", agent.id, error)
            return AgentStatus(ok=False, reason=str(error))
        return AgentStatus(ok=True)