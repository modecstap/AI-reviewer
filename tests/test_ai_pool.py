import contextlib
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest
from cursor_sdk import CursorAgentError

from ai_reviewer.ai_pool import (
    AIPool,
    AgentPrepareError,
    AgentRunError,
    DuplicateAgentError,
    NoAgentsError,
)
from ai_reviewer.ai_pool.cursor import CursorAgentFactory, MissingApiKeyError
from ai_reviewer.ai_pool.cursor import agent as cursor_agent_module
from ai_reviewer.ai_pool.cursor import factory as cursor_factory_module
from ai_reviewer.properties import AgentDefinitionID


class FakeAgent:
    """In-memory agent for pool tests."""

    def __init__(
        self,
        agent_id: AgentDefinitionID,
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
        pool.add_agent(FakeAgent(AgentDefinitionID(name), behavior=behave))
    result = pool.execute()

    assert [agent_id.value for agent_id in result.statuses] == names
    assert all(status.ok for status in result.statuses.values())


def test_one_failure_does_not_stop_others():
    def prepare_fail() -> None:
        raise AgentPrepareError("cannot launch Cursor bridge: down")

    def run_fail() -> None:
        raise AgentRunError("run status: error")

    pool = AIPool()
    pool.add_agent(FakeAgent(AgentDefinitionID("good"), behavior=lambda: None))
    pool.add_agent(FakeAgent(AgentDefinitionID("prep"), behavior=prepare_fail))
    pool.add_agent(FakeAgent(AgentDefinitionID("run"), behavior=run_fail))
    result = pool.execute()

    good = AgentDefinitionID("good")
    prep = AgentDefinitionID("prep")
    run = AgentDefinitionID("run")
    assert result.statuses[good].ok is True
    assert result.statuses[prep].ok is False
    assert result.statuses[prep].reason == "cannot launch Cursor bridge: down"
    assert result.statuses[run].ok is False
    assert result.statuses[run].reason == "run status: error"


def test_execute_without_agents_raises():
    with pytest.raises(NoAgentsError, match="no agents registered"):
        AIPool().execute()


def test_add_agent_rejects_duplicate_id():
    pool = AIPool()
    pool.add_agent(FakeAgent(AgentDefinitionID("alpha")))

    with pytest.raises(DuplicateAgentError, match="agent 'alpha' is already registered"):
        pool.add_agent(FakeAgent(AgentDefinitionID("alpha")))


def test_cursor_factory_check_blank_key(monkeypatch):
    monkeypatch.setenv("CURSOR_API_KEY", " ")
    with pytest.raises(MissingApiKeyError, match="CURSOR_API_KEY is not set"):
        CursorAgentFactory("model").check()


def test_cursor_agent_run_outcomes(tmp_path, monkeypatch):
    calls, outcomes = [], iter(
        ["finished", "error", CursorAgentError("boom", request_id="r1")]
    )
    launch_workspaces = []

    def prompt(prompt, options, client):
        calls.append(options)
        outcome = next(outcomes)
        if isinstance(outcome, Exception):
            raise outcome
        return SimpleNamespace(id="r", status=outcome)

    def launch_bridge(workspace):
        launch_workspaces.append(workspace)
        return contextlib.nullcontext("client")

    monkeypatch.setattr(
        cursor_factory_module, "CursorClient",
        SimpleNamespace(launch_bridge=launch_bridge),
    )
    monkeypatch.setattr(
        cursor_agent_module, "Agent", SimpleNamespace(prompt=prompt),
    )
    monkeypatch.setenv("CURSOR_API_KEY", "key")
    factory = CursorAgentFactory("model")
    with factory:
        success = factory.create(AgentDefinitionID("alpha"), "p", tmp_path)
        bad_status = factory.create(AgentDefinitionID("alpha"), "p", tmp_path)
        prompt_error = factory.create(AgentDefinitionID("alpha"), "p", tmp_path)

        success.run()
        with pytest.raises(AgentRunError, match="^run status: error$"):
            bad_status.run()
        with pytest.raises(AgentRunError, match="^prompt failed: CursorAgentError"):
            prompt_error.run()

    assert success.cursor_agent_id.startswith("agent-")
    assert success.request_id is None
    assert success.run_id == "r"
    assert success.status == "finished"
    assert bad_status.cursor_agent_id.startswith("agent-")
    assert bad_status.run_id == "r"
    assert bad_status.status == "error"
    assert prompt_error.cursor_agent_id.startswith("agent-")
    assert prompt_error.request_id == "r1"

    options = calls[0]
    assert (options.model, options.api_key, options.local.cwd) == (
        "model", "key", str(tmp_path),
    )
    assert options.agent_id.startswith("agent-")
    assert options.agent_id != calls[1].agent_id
    assert launch_workspaces == [str(tmp_path)]


def test_cursor_agent_launch_failure(tmp_path, monkeypatch):
    def launch_bridge(workspace):
        raise OSError("down")

    monkeypatch.setattr(
        cursor_factory_module, "CursorClient",
        SimpleNamespace(launch_bridge=launch_bridge),
    )
    monkeypatch.setenv("CURSOR_API_KEY", "key")
    factory = CursorAgentFactory("model")
    with factory:
        agent = factory.create(AgentDefinitionID("alpha"), "p", tmp_path)
        with pytest.raises(
            AgentPrepareError, match="cannot launch Cursor bridge: down"
        ):
            agent.run()


def test_cursor_agents_share_a_bridge(tmp_path, monkeypatch):
    opened = []
    closed = []
    clients = []

    class Bridge:
        def __init__(self, workspace: str) -> None:
            self.workspace = workspace

        def __enter__(self):
            opened.append(self.workspace)
            return f"client-{self.workspace}"

        def __exit__(self, *args) -> None:
            closed.append(self.workspace)

    def prompt(prompt, options, client):
        clients.append(client)
        return SimpleNamespace(id="r", status="finished")

    monkeypatch.setattr(
        cursor_factory_module, "CursorClient",
        SimpleNamespace(launch_bridge=lambda workspace: Bridge(workspace)),
    )
    monkeypatch.setattr(
        cursor_agent_module, "Agent", SimpleNamespace(prompt=prompt),
    )
    monkeypatch.setenv("CURSOR_API_KEY", "key")
    factory = CursorAgentFactory("model")
    with factory:
        factory.create(AgentDefinitionID("one"), "p", tmp_path).run()
        factory.create(AgentDefinitionID("two"), "p", tmp_path).run()
        assert opened == [str(tmp_path)]
        assert clients == [f"client-{tmp_path}", f"client-{tmp_path}"]
        assert closed == []
    assert closed == [str(tmp_path)]