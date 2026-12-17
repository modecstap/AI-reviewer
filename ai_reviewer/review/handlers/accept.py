"""``AcceptAgentOutputs`` handler: validate property files after agents."""

from ai_reviewer.messages import Broker, Requirement
from ai_reviewer.run_dir import RunDir

from ..facts import AgentOutputsAccepted, RejectedPropertyFile
from ..requirements import AcceptAgentOutputs


class AcceptAgentOutputsHandler:
    """Accepts or removes property output files after agent runs."""

    def __init__(self, broker: Broker) -> None:
        """
        Set up the handler.

        :param broker: broker used to publish accept-step facts
        """
        self._broker = broker

    def handle(self, message: Requirement) -> None:
        """
        Check property files and publish acceptance with rejections.

        :param message: must be ``AcceptAgentOutputs``

        :raises TypeError: when ``message`` is not ``AcceptAgentOutputs``
        """
        if not isinstance(message, AcceptAgentOutputs):
            raise TypeError(
                f"expected AcceptAgentOutputs, got {type(message).__name__}"
            )
        run_dir = RunDir(message.run_dir)
        failure_by_id = {
            failure.property_id: failure for failure in message.failures
        }
        rejected: list[RejectedPropertyFile] = []
        for property_id in message.launched:
            if failure_by_id.get(property_id) is not None:
                run_dir.remove_property_file(property_id)
                continue
            reason = run_dir.check_property_file(property_id)
            if reason is not None:
                run_dir.remove_property_file(property_id)
                rejected.append(
                    RejectedPropertyFile(property_id=property_id, reason=reason)
                )
        self._broker.publish(
            AgentOutputsAccepted(message.run_dir, tuple(rejected))
        )