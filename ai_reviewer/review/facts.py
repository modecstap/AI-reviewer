from dataclasses import dataclass
from pathlib import Path

from ai_reviewer.messages import Fact
from ai_reviewer.properties import AgentDefinitionID


@dataclass(frozen=True)
class ArticlePrepared(Fact):
    """Run dir exists with numbered layout and article markup."""

    run_dir: Path


@dataclass(frozen=True)
class AgentStarted(Fact):
    """An agent began work for one property in a run dir."""

    property_id: AgentDefinitionID
    run_dir: Path


@dataclass(frozen=True)
class AgentSucceeded(Fact):
    """An agent finished without error."""

    property_id: AgentDefinitionID
    run_dir: Path
    cursor_agent_id: str | None = None
    request_id: str | None = None
    run_id: str | None = None
    status: str | None = None


@dataclass(frozen=True)
class AgentFailed(Fact):
    """An agent did not finish successfully."""

    property_id: AgentDefinitionID
    run_dir: Path
    reason: str
    cursor_agent_id: str | None = None
    request_id: str | None = None
    run_id: str | None = None
    status: str | None = None


@dataclass(frozen=True)
class RejectedPropertyFile:
    """Agent output file dropped during accept."""

    property_id: AgentDefinitionID
    reason: str


@dataclass(frozen=True)
class AgentOutputsAccepted(Fact):
    """Property files were checked after agents finished."""

    run_dir: Path
    rejected: tuple[RejectedPropertyFile, ...]


@dataclass(frozen=True)
class ReportJsonWritten(Fact):
    """report.json was written for the run."""

    run_dir: Path


@dataclass(frozen=True)
class ReportPrintStarted(Fact):
    """Printed report generation began."""

    run_dir: Path


@dataclass(frozen=True)
class ReportPrintFinished(Fact):
    """Printed report files were written."""

    run_dir: Path


@dataclass(frozen=True)
class ReviewCompleted(Fact):
    """The review pipeline finished successfully."""

    run_dir: Path


@dataclass(frozen=True)
class ReviewFailed(Fact):
    """The review pipeline failed."""

    reason: str
    run_dir: Path | None


PIPELINE_FACTS = (
    ArticlePrepared,
    AgentStarted,
    AgentSucceeded,
    AgentFailed,
    AgentOutputsAccepted,
    ReportJsonWritten,
    ReportPrintStarted,
    ReportPrintFinished,
    ReviewCompleted,
    ReviewFailed,
)


def is_review_end(fact: Fact) -> bool:
    """
    Whether ``fact`` ends the review pipeline.

    :param fact: delivered pipeline fact

    :return: true for ``ReviewCompleted`` and ``ReviewFailed``
    """
    return isinstance(fact, (ReviewCompleted, ReviewFailed))