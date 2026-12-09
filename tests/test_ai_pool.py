import threading
from pathlib import Path

import pytest

from ai_reviewer.ai_pool import (
    AIPool,
    AgentPrepareError,
    AgentRunError,
    DuplicateAgentError,
    NoAgentsError,
)


class FakeAgent:
    """In-memory agent for pool tests."""

    def __init__(
        self,
        agent_id: str,
        context: str = "",
        working_dir: Path | None = None,
        behavior: object | None = None,
    ) -> None:
        """
        Set up a fake agent.

        :param agent_id: property id of the agent
        :param context: prompt text the agent would run
        :param working_dir: workspace path
        :param behavior: callable run body; default no-op
        """
        self.id = agent_id
        self.context = context
        self.working_dir = working_dir or Path(".")
        self._behavior = behavior if behavior is not None else (lambda: None)

    def run(self) -> None:
        """Run the configured behavior."""
        self._behavior()


def test_agents_run_in_parallel():
    names = ["alpha", "beta", "gamma"]
    barrier = threading.Barrier(3, timeout=5)

    def behave() -> None:
        barrier.wait()

    pool = AIPool()
    for name in names:
        pool.add_agent(FakeAgent(name, behavior=behave))
    result = pool.execute()

    assert list(result.statuses) == names
    assert all(status.ok for status in result.statuses.values())


def test_one_failure_does_not_stop_others():
    def prepare_fail() -> None:
        raise AgentPrepareError("cannot launch Cursor bridge: down")

    def run_fail() -> None:
        raise AgentRunError("run status: error")

    pool = AIPool()
    pool.add_agent(FakeAgent("good", behavior=lambda: None))
    pool.add_agent(FakeAgent("prep", behavior=prepare_fail))
    pool.add_agent(FakeAgent("run", behavior=run_fail))
    result = pool.execute()

    assert result.statuses["good"].ok is True
    assert result.statuses["prep"].ok is False
    assert result.statuses["prep"].reason == "cannot launch Cursor bridge: down"
    assert result.statuses["run"].ok is False
    assert result.statuses["run"].reason == "run status: error"


def test_execute_without_agents_raises():
    with pytest.raises(NoAgentsError, match="no agents registered"):
        AIPool().execute()


def test_add_agent_rejects_duplicate_id():
    pool = AIPool()
    pool.add_agent(FakeAgent("alpha"))

    with pytest.raises(DuplicateAgentError, match="agent 'alpha' is already registered"):
        pool.add_agent(FakeAgent("alpha"))