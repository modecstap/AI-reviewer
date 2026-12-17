from dataclasses import dataclass
from pathlib import Path

from ai_reviewer.messages import Requirement
from ai_reviewer.properties import AgentDefinitionID

from .facts import AgentFailed


@dataclass(frozen=True)
class ReviewArticle(Requirement):
    """Start a full article review from the CLI."""

    article: Path
    output_dir: Path


@dataclass(frozen=True)
class PrepareArticle(Requirement):
    """Split the article, number a run dir, and write article markup."""

    article: Path
    output_dir: Path


@dataclass(frozen=True)
class LaunchAgents(Requirement):
    """Run the review agents for the given property ids in parallel."""

    run_dir: Path
    property_ids: tuple[AgentDefinitionID, ...]


@dataclass(frozen=True)
class AcceptAgentOutputs(Requirement):
    """Validate and accept property output files after agents finish."""

    run_dir: Path
    launched: tuple[AgentDefinitionID, ...]
    failures: tuple[AgentFailed, ...]


@dataclass(frozen=True)
class BuildReport(Requirement):
    """Build the in-memory report from the run dir."""

    run_dir: Path


@dataclass(frozen=True)
class WriteReportJson(Requirement):
    """Write ``report.json`` for the run."""

    run_dir: Path


@dataclass(frozen=True)
class PrintReport(Requirement):
    """Write printed report files for the run."""

    run_dir: Path