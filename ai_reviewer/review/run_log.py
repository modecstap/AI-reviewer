"""Log subscriber for pipeline facts."""

import logging
from pathlib import Path

from ai_reviewer.messages import Fact
from ai_reviewer.properties import AgentDefinitionID

from .facts import (
    AgentFailed,
    AgentOutputsAccepted,
    AgentStarted,
    AgentSucceeded,
    ArticlePrepared,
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

    def receive(self, message: Fact) -> None:
        """
        Log ``message`` at the appropriate level.

        :param message: fact delivered by the broker
        """
        try:
            self._emit(message)
        except Exception:
            logger.exception("run log subscriber failed for %s", type(message).__name__)

    def _emit(self, message: Fact) -> None:
        if isinstance(message, ArticlePrepared):
            logger.info("article prepared, run_dir=%s", message.run_dir)
            return
        if isinstance(message, AgentStarted):
            logger.info(
                "agent %s starting, run_dir=%s",
                message.property_id,
                message.run_dir,
            )
            return
        if isinstance(message, AgentSucceeded):
            self._log_agent_terminal(message.property_id, message.run_dir, None, message)
            return
        if isinstance(message, AgentFailed):
            self._log_agent_terminal(
                message.property_id, message.run_dir, message.reason, message
            )
            return
        if isinstance(message, AgentOutputsAccepted):
            logger.info("agent outputs accepted, run_dir=%s", message.run_dir)
            for rejected in message.rejected:
                self._log_rejected(rejected, message.run_dir)
            return
        if isinstance(message, ReportJsonWritten):
            logger.info("report.json written, run_dir=%s", message.run_dir)
            return
        if isinstance(message, ReportPrintStarted):
            logger.info("report print started, run_dir=%s", message.run_dir)
            return
        if isinstance(message, ReportPrintFinished):
            logger.info("report print finished, run_dir=%s", message.run_dir)
            return
        if isinstance(message, ReviewCompleted):
            logger.info("review completed, run_dir=%s", message.run_dir)
            return
        if isinstance(message, ReviewFailed):
            logger.info(
                "review failed, reason=%s, run_dir=%s",
                message.reason,
                message.run_dir,
            )
            return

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