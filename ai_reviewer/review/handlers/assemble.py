"""``AssembleAndWriteReport`` handler: accept outputs, report, print."""

from ai_reviewer.ai_pool import AgentStatus
from ai_reviewer.messages import Broker, Requirement
from ai_reviewer.properties import AgentDefinitionID, PropertyCatalog
from ai_reviewer.report import ReportFactory, WriteStrategyFactory
from ai_reviewer.report.printer import RUSSIAN_LABELS, ReportPrinter
from ai_reviewer.run_dir import RunDir

from ..facts import (
    AgentOutputsAccepted,
    RejectedPropertyFile,
    ReportJsonWritten,
    ReportPrintFinished,
    ReportPrintStarted,
    ReviewCompleted,
)
from ..requirements import AssembleAndWriteReport


class AssembleAndWriteReportHandler:
    """Accepts agent files, writes ``report.json`` and printed files."""

    def __init__(self, broker: Broker, catalog: PropertyCatalog) -> None:
        """
        Set up the handler.

        :param broker: broker used to publish assemble-step facts
        :param catalog: property catalog for report labels
        """
        self._broker = broker
        self._catalog = catalog
        self._report_factory = ReportFactory()
        self._write_strategy_factory = WriteStrategyFactory()
        self._report_printer = ReportPrinter()

    def handle(self, message: Requirement) -> None:
        """
        Accept outputs, build the report, write json and printed files.

        :param message: must be ``AssembleAndWriteReport``

        :raises TypeError: when ``message`` is not ``AssembleAndWriteReport``
        :raises ReportError: when the report cannot be built, written or printed
        :raises RunDirReadError: when a run dir file cannot be read
        :raises RunDirWriteError: when a run dir file cannot be written
        """
        if not isinstance(message, AssembleAndWriteReport):
            raise TypeError(
                f"expected AssembleAndWriteReport, got {type(message).__name__}"
            )
        run_dir = RunDir(message.run_dir)
        statuses = self._agent_statuses(message.launched, message.failed)
        rejected_pairs = run_dir.accept_agent_outputs(
            list(message.launched), statuses
        )
        rejected = tuple(
            RejectedPropertyFile(property_id=agent_id, reason=reason)
            for agent_id, reason in rejected_pairs
        )
        self._broker.publish(
            AgentOutputsAccepted(message.run_dir, rejected)
        )
        report = self._report_factory.from_claims(
            run_dir.read_article(), run_dir.read_claims()
        )
        strategies = self._write_strategy_factory
        report.write(strategies.json(run_dir.path))
        self._broker.publish(ReportJsonWritten(message.run_dir))
        self._broker.publish(ReportPrintStarted(message.run_dir))
        labels = RUSSIAN_LABELS.with_names(
            self._catalog.names(RUSSIAN_LABELS.language)
        )
        report.write(
            strategies.printed(
                self._report_printer, labels, run_dir.path
            )
        )
        self._broker.publish(ReportPrintFinished(message.run_dir))
        self._broker.publish(ReviewCompleted(message.run_dir))

    def _agent_statuses(
        self,
        launched: tuple[AgentDefinitionID, ...],
        failed: tuple[AgentDefinitionID, ...],
    ) -> dict[AgentDefinitionID, AgentStatus]:
        """
        Map launched property ids to pool statuses.

        :param launched: property ids that were started
        :param failed: property ids whose agent runs failed

        :return: statuses by property id
        """
        failed_ids = set(failed)
        return {
            agent_id: AgentStatus(ok=agent_id not in failed_ids)
            for agent_id in launched
        }