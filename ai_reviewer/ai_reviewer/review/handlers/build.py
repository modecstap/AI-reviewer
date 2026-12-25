"""``BuildReport`` handler: assemble the in-memory report."""

from ai_reviewer.messages import Requirement
from ai_reviewer.report import ReportFactory
from ai_reviewer.run_dir import RunDir

from ..built_report import BuiltReport
from ..requirements import BuildReport


class BuildReportHandler:
    """Reads claims and stores the in-memory report; publishes no fact."""

    def __init__(self, built: BuiltReport) -> None:
        """
        Set up the handler.

        :param built: holder for the report between pipeline steps
        """
        self._built = built
        self._report_factory = ReportFactory()

    def handle(self, message: Requirement) -> None:
        """
        Build the report from the run dir and store it.

        :param message: must be ``BuildReport``

        :raises TypeError: when ``message`` is not ``BuildReport``
        :raises ReportError: when the report cannot be built
        :raises RunDirReadError: when a run dir file cannot be read
        """
        if not isinstance(message, BuildReport):
            raise TypeError(f"expected BuildReport, got {type(message).__name__}")
        run_dir = RunDir(message.run_dir)
        report = self._report_factory.from_claims(
            run_dir.read_article(), run_dir.read_claims()
        )
        self._built.store(report)