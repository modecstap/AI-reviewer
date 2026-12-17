"""Log subscriber for pipeline facts."""

import logging
from pathlib import Path
from typing import Callable

from ai_reviewer.messages import Fact
from ai_reviewer.properties import AgentDefinitionID

from .facts import (
    AgentFailed,
    AgentOutputsAccepted,
    AgentStarted,
    AgentSucceeded,
    ArticlePrepared,
    PIPELINE_FACTS,
    RejectedPropertyFile,
    ReportJsonWritten,
    ReportPrintFinished,
    ReportPrintStarted,
    ReviewCompleted,
    ReviewFailed,
)

logger = logging.getLogger(__name__)


class RunLog:
    """Writes human-readable lines for each pipeline fact."""

    def __init__(self) -> None:
        """Build dispatch table; keys must match ``PIPELINE_FACTS`` exactly."""
        self._handlers: dict[type[Fact], Callable[[Fact], None]] = {
            ArticlePrepared: self._article_prepared,
            AgentStarted: self._agent_started,
            AgentSucceeded: self._agent_succeeded,
            AgentFailed: self._agent_failed,
            AgentOutputsAccepted: self._agent_outputs_accepted,
            ReportJsonWritten: self._report_json_written,
            ReportPrintStarted: self._report_print_started,
            ReportPrintFinished: self._report_print_finished,
            ReviewCompleted: self._review_completed,
            ReviewFailed: self._review_failed,
        }
        if set(self._handlers) != set(PIPELINE_FACTS):
            raise RuntimeError("RunLog handlers do not match PIPELINE_FACTS")

    def receive(self, message: Fact) -> None:
        """
        Log ``message`` at the appropriate level.

        :param message: fact delivered by the broker
        """
        try:
            handler = self._handlers.get(type(message))
            if handler is not None:
                handler(message)
        except Exception:
            logger.exception("run log subscriber failed for %s", type(message).__name__)

    def _article_prepared(self, message: Fact) -> None:
        if not isinstance(message, ArticlePrepared):
            return
        logger.info("article prepared, run_dir=%s", message.run_dir)

    def _agent_started(self, message: Fact) -> None:
        if not isinstance(message, AgentStarted):
            return
        logger.info(
            "agent %s starting, run_dir=%s",
            message.property_id,
            message.run_dir,
        )

    def _agent_succeeded(self, message: Fact) -> None:
        if not isinstance(message, AgentSucceeded):
            return
        self._log_agent_terminal(message.property_id, message.run_dir, None, message)

    def _agent_failed(self, message: Fact) -> None:
        if not isinstance(message, AgentFailed):
            return
        self._log_agent_terminal(
            message.property_id, message.run_dir, message.reason, message
        )

    def _agent_outputs_accepted(self, message: Fact) -> None:
        if not isinstance(message, AgentOutputsAccepted):
            return
        logger.info("agent outputs accepted, run_dir=%s", message.run_dir)
        for rejected in message.rejected:
            self._log_rejected(rejected, message.run_dir)

    def _report_json_written(self, message: Fact) -> None:
        if not isinstance(message, ReportJsonWritten):
            return
        logger.info("report.json written, run_dir=%s", message.run_dir)

    def _report_print_started(self, message: Fact) -> None:
        if not isinstance(message, ReportPrintStarted):
            return
        logger.info("report print started, run_dir=%s", message.run_dir)

    def _report_print_finished(self, message: Fact) -> None:
        if not isinstance(message, ReportPrintFinished):
            return
        logger.info("report print finished, run_dir=%s", message.run_dir)

    def _review_completed(self, message: Fact) -> None:
        if not isinstance(message, ReviewCompleted):
            return
        logger.info("review completed, run_dir=%s", message.run_dir)

    def _review_failed(self, message: Fact) -> None:
        if not isinstance(message, ReviewFailed):
            return
        logger.info(
            "review failed, reason=%s, run_dir=%s",
            message.reason,
            message.run_dir,
        )

    def _log_agent_terminal(
        self,
        property_id: AgentDefinitionID,
        run_dir: Path,
        reason: str | None,
        message: AgentSucceeded | AgentFailed,
    ) -> None:
        extras = self._cursor_extras(message)
        if reason is None:
            logger.info(
                "agent %s succeeded, run_dir=%s%s",
                property_id,
                run_dir,
                extras,
            )
            return
        logger.warning(
            "agent %s failed: %s, run_dir=%s%s",
            property_id,
            reason,
            run_dir,
            extras,
        )

    def _log_rejected(self, rejected: RejectedPropertyFile, run_dir: Path) -> None:
        logger.warning(
            "agent %s failed: %s, run_dir=%s",
            rejected.property_id,
            rejected.reason,
            run_dir,
        )

    def _cursor_extras(self, message: AgentSucceeded | AgentFailed) -> str:
        parts: list[str] = []
        if message.cursor_agent_id is not None:
            parts.append(f"cursor_agent_id={message.cursor_agent_id}")
        if message.request_id is not None:
            parts.append(f"request_id={message.request_id}")
        if message.run_id is not None:
            parts.append(f"run_id={message.run_id}")
        if message.status is not None:
            parts.append(f"status={message.status}")
        if not parts:
            return ""
        return ", " + ", ".join(parts)