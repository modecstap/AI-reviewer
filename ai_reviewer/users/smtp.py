import smtplib
from email.message import EmailMessage

from ai_reviewer.users.errors import MailDeliveryFailed


class SmtpMail:
    """Deliver account letters over SMTP with STARTTLS."""

    def __init__(
        self,
        host: str,
        port: int,
        username: str,
        password: str,
        smtp_from: str,
    ) -> None:
        """
        Remember SMTP connection settings.

        :param host: SMTP server host name
        :param port: SMTP server port
        :param username: AUTH user name
        :param password: AUTH password
        :param smtp_from: sender address for outbound letters
        """
        self._host = host
        self._port = port
        self._username = username
        self._password = password
        self._smtp_from = smtp_from

    def send(self, recipient: str, subject: str, body: str) -> None:
        """
        Send one plain-text message.

        :param recipient: destination address
        :param subject: message subject
        :param body: plain-text body

        :raises MailDeliveryFailed: when the SMTP session cannot complete
        """
        message = EmailMessage()
        message["From"] = self._smtp_from
        message["To"] = recipient
        message["Subject"] = subject
        message.set_content(body, charset="utf-8")
        try:
            with smtplib.SMTP(self._host, self._port, timeout=30) as client:
                client.ehlo()
                client.starttls()
                client.ehlo()
                client.login(self._username, self._password)
                client.send_message(message)
        except (OSError, smtplib.SMTPException) as exc:
            raise MailDeliveryFailed from exc