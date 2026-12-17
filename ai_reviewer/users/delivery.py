from dataclasses import dataclass

from ai_reviewer.users.account import Account
from ai_reviewer.users.deps import AccountDeps
from ai_reviewer.users.errors import MailDeliveryFailed
from ai_reviewer.users.store import AccountTransaction


@dataclass(frozen=True)
class PendingTokenMail:
    """Account row and letter pending persistence and SMTP delivery."""

    transaction: AccountTransaction
    account: Account
    subject: str
    body: str
    insert: bool


class TokenDelivery:
    """Persist a token-bearing account row, send mail, roll back on SMTP failure."""

    def __init__(self, deps: AccountDeps) -> None:
        """
        Bind shared account dependencies.

        :param deps: store, mailer, and public URL
        """
        self._deps = deps

    def commit(self, pending: PendingTokenMail) -> None:
        """
        Stage the account change, send the letter, then commit or roll back.

        :param pending: transaction, account, letter text, and insert flag

        :raises MailDeliveryFailed: when SMTP delivery fails after staging
        """
        if pending.insert:
            pending.transaction.add(pending.account)
        else:
            pending.transaction.save(pending.account)
        try:
            self._deps.mail.send(
                pending.account.email,
                pending.subject,
                pending.body,
            )
        except MailDeliveryFailed:
            pending.transaction.rollback()
            raise
        pending.transaction.commit()