"""WebSocket JSON for pipeline facts."""

from ai_reviewer.messages import Fact
from ai_reviewer.review.facts import (
    AgentFailed,
    AgentOutputsAccepted,
    AgentStarted,
    AgentSucceeded,
    ArticlePrepared,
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

    def object(self, fact: Fact, review_id: str) -> dict:
        """
        Build the JSON object for one pipeline fact.

        :param fact: fact delivered by the review broker
        :param review_id: in-memory id for the HTTP review session

        :raises FactJsonError: when ``fact`` is not a known pipeline fact

        :return: WebSocket payload without paths or Cursor SDK fields
        """
        if isinstance(fact, ArticlePrepared):
            return self._base(fact, review_id)
        if isinstance(fact, AgentStarted):
            return self._with_property(fact, review_id)
        if isinstance(fact, AgentSucceeded):
            return self._with_property(fact, review_id)
        if isinstance(fact, AgentFailed):
            payload = self._with_property(fact, review_id)
            payload["reason"] = fact.reason
            return payload
        if isinstance(fact, AgentOutputsAccepted):
            return self._agent_outputs_accepted(fact, review_id)
        if isinstance(fact, ReportJsonWritten):
            return self._base(fact, review_id)
        if isinstance(fact, ReportPrintStarted):
            return self._base(fact, review_id)
        if isinstance(fact, ReportPrintFinished):
            return self._base(fact, review_id)
        if isinstance(fact, ReviewCompleted):
            return self._base(fact, review_id)
        if isinstance(fact, ReviewFailed):
            payload = self._base(fact, review_id)
            payload["reason"] = fact.reason
            return payload
        raise FactJsonError(f"unsupported fact type {type(fact).__name__}")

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