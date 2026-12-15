"""Successful review path exposed to the CLI after ``ReviewCompleted``."""

from pathlib import Path

from ai_reviewer.messages import Fact

from .facts import ReviewCompleted


class ReviewOutcome:
    """Stores the run dir path once the review pipeline succeeds."""

    def __init__(self) -> None:
        """Start with no completed run."""
        self.path: Path | None = None

    def receive(self, message: Fact) -> None:
        """
        Record the run dir from a terminal success fact.

        :param message: fact delivered by the broker
        """
        if isinstance(message, ReviewCompleted):
            self.path = message.run_dir