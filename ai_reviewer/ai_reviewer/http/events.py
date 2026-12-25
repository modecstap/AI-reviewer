"""WebSocket JSON for pipeline facts."""

from typing import Callable

from ai_reviewer.messages import Fact
from ai_reviewer.review.facts import (
    AgentFailed,
    AgentOutputsAccepted,
    AgentStarted,
    AgentSucceeded,
    ArticlePrepared,
    PIPELINE_FACTS,
    ReportJsonWritten,
    ReportPrintFinished,
    ReportPrintStarted,
    ReviewCompleted,
    ReviewFailed,
)


class FactJsonError(Exception):
    """``FactJson`` cannot serialize a fact."""


class FactJson:
    """Maps pipeline facts to WebSocket JSON objects."""

    def __init__(self) -> None:
        """Build dispatch table; keys must match ``PIPELINE_FACTS`` exactly."""
        self._handlers: dict[type[Fact], Callable[[Fact, str], dict]] = {
            ArticlePrepared: self._base_fact,
            AgentStarted: self._with_property_fact,
            AgentSucceeded: self._with_property_fact,
            AgentFailed: self._agent_failed,
            AgentOutputsAccepted: self._agent_outputs_accepted_fact,
            ReportJsonWritten: self._base_fact,
            ReportPrintStarted: self._base_fact,
            ReportPrintFinished: self._base_fact,
            ReviewCompleted: self._base_fact,
            ReviewFailed: self._review_failed,
        }
        if set(self._handlers) != set(PIPELINE_FACTS):
            raise RuntimeError("FactJson handlers do not match PIPELINE_FACTS")

    def object(self, fact: Fact, review_id: str) -> dict:
        """
        Build the JSON object for one pipeline fact.

        :param fact: fact delivered by the review broker
        :param review_id: in-memory id for the HTTP review session

        :raises FactJsonError: when ``fact`` is not a known pipeline fact

        :return: WebSocket payload without paths or Cursor SDK fields
        """
        handler = self._handlers.get(type(fact))
        if handler is None:
            raise FactJsonError(f"unsupported fact type {type(fact).__name__}")
        return handler(fact, review_id)

    def _base_fact(self, fact: Fact, review_id: str) -> dict:
        if not isinstance(
            fact,
            (
                ArticlePrepared,
                ReportJsonWritten,
                ReportPrintStarted,
                ReportPrintFinished,
                ReviewCompleted,
            ),
        ):
            raise FactJsonError(f"unsupported fact type {type(fact).__name__}")
        return self._base(fact, review_id)

    def _with_property_fact(self, fact: Fact, review_id: str) -> dict:
        if not isinstance(fact, (AgentStarted, AgentSucceeded, AgentFailed)):
            raise FactJsonError(f"unsupported fact type {type(fact).__name__}")
        return self._with_property(fact, review_id)

    def _agent_failed(self, fact: Fact, review_id: str) -> dict:
        if not isinstance(fact, AgentFailed):
            raise FactJsonError(f"unsupported fact type {type(fact).__name__}")
        payload = self._with_property(fact, review_id)
        payload["reason"] = fact.reason
        return payload

    def _agent_outputs_accepted_fact(self, fact: Fact, review_id: str) -> dict:
        if not isinstance(fact, AgentOutputsAccepted):
            raise FactJsonError(f"unsupported fact type {type(fact).__name__}")
        return self._agent_outputs_accepted(fact, review_id)

    def _review_failed(self, fact: Fact, review_id: str) -> dict:
        if not isinstance(fact, ReviewFailed):
            raise FactJsonError(f"unsupported fact type {type(fact).__name__}")
        payload = self._base(fact, review_id)
        payload["reason"] = fact.reason
        return payload

    def _base(self, fact: Fact, review_id: str) -> dict:
        """Return ``type`` and ``review_id`` for any supported fact."""
        return {"type": type(fact).__name__, "review_id": review_id}

    def _with_property(
        self,
        fact: AgentStarted | AgentSucceeded | AgentFailed,
        review_id: str,
    ) -> dict:
        """Add ``property_id`` for per-agent facts."""
        payload = self._base(fact, review_id)
        payload["property_id"] = str(fact.property_id)
        return payload

    def _agent_outputs_accepted(
        self,
        fact: AgentOutputsAccepted,
        review_id: str,
    ) -> dict:
        """Add ``rejected`` entries for accepted agent outputs."""
        payload = self._base(fact, review_id)
        payload["rejected"] = [
            {
                "property_id": str(rejected.property_id),
                "reason": rejected.reason,
            }
            for rejected in fact.rejected
        ]
        return payload