"""``PrintReport`` handler: write html, css, and pdf."""

from dataclasses import dataclass

from ai_reviewer.messages import Broker, Requirement
from ai_reviewer.properties import PropertyCatalog
from ai_reviewer.report import WriteStrategyFactory
from ai_reviewer.report.printer import ReportLabels, ReportPrinter
from ai_reviewer.run_dir import RunDir

from ..built_report import BuiltReport
from ..facts import ReportPrintFinished, ReportPrintStarted
from ..requirements import PrintReport


@dataclass(frozen=True)
class PrintReportDeps:
    """Dependencies for printing the report after json is written."""

    broker: Broker
    catalog: PropertyCatalog
    labels: ReportLabels
    built: BuiltReport


class PrintReportHandler:
    """Writes printed report files from the stored in-memory report."""

    def __init__(self, deps: PrintReportDeps) -> None:
        """
        Set up the handler.

        :param deps: broker, catalog, labels, and built report holder
        """
        self._deps = deps
        self._write_strategy_factory = WriteStrategyFactory()
        self._report_printer = ReportPrinter()

    def handle(self, message: Requirement) -> None:
        """
        Publish print started, write printed files, publish print finished.

        :param message: must be ``PrintReport``

        :raises TypeError: when ``message`` is not ``PrintReport``
        :raises ReportError: when the report cannot be printed
        """
        if not isinstance(message, PrintReport):
            raise TypeError(f"expected PrintReport, got {type(message).__name__}")
        run_dir = RunDir(message.run_dir)
        report = self._deps.built.report()
        self._deps.broker.publish(ReportPrintStarted(message.run_dir))
        labels = self._deps.labels.with_names(
            self._deps.catalog.names(self._deps.labels.language)
        )
        report.write(
            self._write_strategy_factory.printed(
                self._report_printer, labels, run_dir.path
            )
        )
        self._deps.broker.publish(ReportPrintFinished(message.run_dir))