from typing import Protocol


class AccountMail(Protocol):
    """Outbound account email delivery."""

    def send(self, recipient: str, subject: str, body: str) -> None:
        """
        Deliver one message.

        :param recipient: destination address spelling from the user row
        :param subject: message subject
        :param body: plain-text body

        :raises MailDeliveryFailed: when delivery cannot complete
        """
        ...