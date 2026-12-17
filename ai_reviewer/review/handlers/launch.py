"""``LaunchAgents`` handler: prompts, parallel pool, agent facts."""

from ai_reviewer.ai_pool import AIPool, NoAgentsError
from ai_reviewer.ai_pool.cursor import CursorAgentFactory
from ai_reviewer.brief import PromptBuilder, PropertyDocsError
from ai_reviewer.messages import Broker, Requirement
from ai_reviewer.properties import AgentDefinitionID, PropertyCatalog
from ai_reviewer.run_dir import RunDir

from ..requirements import LaunchAgents
from .publishing_agent import PublishingAgent


class LaunchAgentsHandler:
    """Builds prompts and runs review agents in parallel."""

    def __init__(
        self,
        broker: Broker,
        factory: CursorAgentFactory,
        catalog: PropertyCatalog,
    ) -> None:
        """
        Set up the handler.

        :param broker: broker used to publish agent facts
        :param factory: creates agents that share one Cursor bridge
        :param catalog: property definitions and docs
        """
        self._broker = broker
        self._factory = factory
        self._catalog = catalog
        self._prompt_builder = PromptBuilder()

    def handle(self, message: Requirement) -> None:
        """
        Run agents for the requested property ids in ``message``.

        :param message: must be ``LaunchAgents``

        :raises TypeError: when ``message`` is not ``LaunchAgents``
        :raises PropertyDocsError: when property docs cannot be read
        :raises NoAgentsError: when there are no agents to run
        :raises PoolStartError: when the pool cannot start
        :raises MissingApiKeyError: when the factory cannot create agents
        """
        if not isinstance(message, LaunchAgents):
            raise TypeError(f"expected LaunchAgents, got {type(message).__name__}")
        run_dir = RunDir(message.run_dir)
        try:
            prompts = self._collect_prompts(message.property_ids, run_dir)
        except PropertyDocsError:
            run_dir.remove()
            raise
        if not message.property_ids or not prompts:
            run_dir.remove()
            raise NoAgentsError("no agents registered")
        self._run_pool(prompts, run_dir)

    def _run_pool(
        self,
        prompts: dict[AgentDefinitionID, str],
        run_dir: RunDir,
    ) -> None:
        """
        Create agents, run them, and close the shared bridge.

        :param prompts: review prompt text by property id
        :param run_dir: workspace for every agent
        """
        with self._factory:
            pool = AIPool()
            for property_id, prompt in prompts.items():
                agent = self._factory.create(
                    property_id, prompt, run_dir.path
                )
                pool.add_agent(
                    PublishingAgent(self._broker, agent)
                )
            pool.execute()

    def _collect_prompts(
        self,
        property_ids: tuple[AgentDefinitionID, ...],
        run_dir: RunDir,
    ) -> dict[AgentDefinitionID, str]:
        """
        Build review prompts for the given property ids.

        :param property_ids: property ids to launch
        :param run_dir: run dir for prompt paths

        :raises PropertyDocsError: when a property's docs cannot be read

        :return: prompts by property id
        """
        definitions = {
            definition.id: definition
            for definition in self._catalog.agents()
        }
        prompts: dict[AgentDefinitionID, str] = {}
        for property_id in property_ids:
            definition = definitions.get(property_id)
            if definition is None:
                continue
            prompts[property_id] = self._prompt_builder.build(
                definition, run_dir
            )
        return prompts