from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from ai_reviewer.users.access_token import AccessTokens
from ai_reviewer.users.authenticate import AuthenticateAccessToken
from ai_reviewer.users.confirm import ConfirmAccount
from ai_reviewer.users.deps import AccountDeps
from ai_reviewer.users.forgot import ForgotPassword
from ai_reviewer.users.login import LoginAccount
from ai_reviewer.users.mail import AccountMail
from ai_reviewer.users.postgres import PostgresAccountStore
from ai_reviewer.users.register import RegisterAccount
from ai_reviewer.users.resend import ResendConfirmation
from ai_reviewer.users.reset import ResetPassword
from ai_reviewer.users.settings import AccountSettings
from ai_reviewer.users.smtp import SmtpMail


class AccountApi:
    """Composition root for account use cases and access-token verification."""

    def __init__(
        self,
        settings: AccountSettings,
        mail: AccountMail | None = None,
    ) -> None:
        """
        Wire PostgreSQL storage, mail delivery, and account use cases.

        :param settings: database, JWT, public URL, and SMTP configuration
        :param mail: optional mailer override for tests; when omitted, uses SMTP
        """
        self._engine = create_engine(settings.database_url, pool_pre_ping=True)
        session_factory = sessionmaker[Session](bind=self._engine)
        store = PostgresAccountStore(session_factory)
        access_tokens = AccessTokens(settings.jwt_secret)
        if mail is None:
            mail = SmtpMail(
                host=settings.smtp_host,
                port=settings.smtp_port,
                username=settings.smtp_username,
                password=settings.smtp_password,
                smtp_from=settings.smtp_from,
            )
        deps = AccountDeps(
            store=store,
            mail=mail,
            public_url=settings.public_url,
            access_tokens=access_tokens,
        )
        self.access_tokens = access_tokens
        self.authenticate = AuthenticateAccessToken(store)
        self.register = RegisterAccount(deps)
        self.login = LoginAccount(deps)
        self.confirm = ConfirmAccount(deps)
        self.resend = ResendConfirmation(deps)
        self.forgot = ForgotPassword(deps)
        self.reset = ResetPassword(deps)