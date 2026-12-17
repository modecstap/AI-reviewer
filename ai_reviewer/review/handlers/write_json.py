"""``WriteReportJson`` handler: write ``report.json``."""

from ai_reviewer.messages import Broker, Requirement
from ai_reviewer.report import WriteStrategyFactory
from ai_reviewer.run_dir import RunDir

from ..built_report import BuiltReport
from ..facts import ReportJsonWritten
from ..requirements import WriteReportJson


class WriteReportJsonHandler:
    """Writes ``report.json`` from the stored in-memory report."""

    def __init__(self, broker: Broker, built: BuiltReport) -> None:
        """
        Set up the handler.

        :param broker: broker used to publish json-written facts
        :param built: holder for the built report
        """
        self._broker = broker
        self._built = built
        self._write_strategy_factory = WriteStrategyFactory()

    def handle(self, message: Requirement) -> None:
        """
        Write ``report.json`` and publish ``ReportJsonWritten``.

        :param message: must be ``WriteReportJson``

        :raises TypeError: when ``message`` is not ``WriteReportJson``
        :raises ReportError: when the report cannot be written
        """
        if not isinstance(message, WriteReportJson):
            raise TypeError(
                f"expected WriteReportJson, got {type(message).__name__}"
            )
        run_dir = RunDir(message.run_dir)
        report = self._built.report()
        report.write(self._write_strategy_factory.json(run_dir.path))
        self._broker.publish(ReportJsonWritten(message.run_dir))