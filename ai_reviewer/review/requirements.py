from dataclasses import dataclass
from pathlib import Path

from ai_reviewer.messages import Requirement
from ai_reviewer.properties import AgentDefinitionID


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
class AssembleAndWriteReport(Requirement):
    """Accept agent outputs, build the report, and write json and printed files."""

    run_dir: Path
    launched: tuple[AgentDefinitionID, ...]
    failed: tuple[AgentDefinitionID, ...]