"""Run-dir cleanup when a review fails."""

from pathlib import Path

from ai_reviewer.ai_pool import NoAgentsError
from ai_reviewer.brief import PropertyDocsError
from ai_reviewer.run_dir import RunDir


class FailedRunDir:
    """Removes the run dir only for the failures that did so before."""

    @staticmethod
    def release(error: Exception, run_dir: Path | None) -> None:
        """
        Drop the numbered run dir when the error warrants it.

        :param error: failure that stopped the pipeline
        :param run_dir: path when prepare succeeded, else ``None``
        """
        if run_dir is None:
            return
        if isinstance(error, (PropertyDocsError, NoAgentsError)):
            RunDir(run_dir).remove()