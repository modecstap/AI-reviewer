import os
import threading
from contextlib import AbstractContextManager
from pathlib import Path

from cursor_sdk import (
    AgentOptions,
    CursorAgentError,
    CursorClient,
    LocalAgentOptions,
    ModelSelection,
)

from ai_reviewer.properties import AgentDefinitionID

from ..agent import AgentPrepareError
from ..errors import PoolStartError
from .agent import CursorAgent


class MissingApiKeyError(PoolStartError):
    """``CURSOR_API_KEY`` is unset or blank."""


class CursorAgentFactory:
    """Builds Cursor agents that share one Cursor bridge."""

    def __init__(self, model: ModelSelection) -> None:
        """
        Set up the factory.

        :param model: Cursor model every agent runs on
        """
        self._model = model
        self._lock = threading.Lock()
        self._workspace: Path | None = None
        self._bridge: AbstractContextManager[CursorClient] | None = None
        self._client: CursorClient | None = None
        self._prepare_error: AgentPrepareError | None = None

    def check(self) -> None:
        """
        Check that the Cursor API key is set; called before the run dir exists.

        :raises MissingApiKeyError: when ``CURSOR_API_KEY`` is unset or blank
        """
        self._api_key()

    def create(
        self,
        property_id: AgentDefinitionID,
        context: str,
        working_dir: Path,
    ) -> CursorAgent:
        """
        Build a Cursor agent for one property review.

        :param property_id: property id of the agent
        :param context: review prompt text
        :param working_dir: workspace the agent runs in

        :raises MissingApiKeyError: when ``CURSOR_API_KEY`` is unset or blank

        :return: configured Cursor agent
        """
        with self._lock:
            if self._workspace is None:
                self._workspace = working_dir
        options = AgentOptions(
            model=self._model,
            api_key=self._api_key(),
            local=LocalAgentOptions(cwd=str(working_dir)),
        )
        return CursorAgent(property_id, context, options, self._ensure_client)

    def __enter__(self) -> "CursorAgentFactory":
        """
        Open the factory session that owns the shared bridge.

        :return: this factory
        """
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: object,
    ) -> None:
        """
        Close the shared Cursor bridge if it was launched.

        :param exc_type: exception type if the block failed
        :param exc: exception instance if the block failed
        :param traceback: traceback if the block failed
        """
        with self._lock:
            bridge = self._bridge
            self._bridge = None
            self._client = None
            self._prepare_error = None
            self._workspace = None
        if bridge is not None:
            bridge.__exit__(exc_type, exc, traceback)

    def _ensure_client(self) -> CursorClient:
        """
        Return the shared client, launching the bridge if needed.

        :raises AgentPrepareError: when the Cursor bridge cannot start

        :return: the shared Cursor client
        """
        with self._lock:
            if self._prepare_error is not None:
                raise AgentPrepareError(str(self._prepare_error))
            if self._client is None:
                self._launch()
            assert self._client is not None
            return self._client

    def _launch(self) -> None:
        """
        Start the shared Cursor bridge for the factory workspace.

        :raises AgentPrepareError: when the Cursor bridge cannot start
        """
        try:
            bridge = CursorClient.launch_bridge(
                workspace=str(self._workspace)
            )
            self._client = bridge.__enter__()
        except (CursorAgentError, OSError) as error:
            self._prepare_error = AgentPrepareError(
                f"cannot launch Cursor bridge: {error}"
            )
            raise self._prepare_error from error
        self._bridge = bridge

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
