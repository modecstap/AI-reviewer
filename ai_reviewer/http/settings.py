"""HTTP process configuration from environment variables."""

from dataclasses import dataclass

from ai_reviewer.users.settings import AccountSettings

_REQUIRED_NAMES = (
    "AI_REVIEWER_DATABASE_URL",
    "AI_REVIEWER_JWT_SECRET",
    "AI_REVIEWER_PUBLIC_URL",
    "AI_REVIEWER_SMTP_HOST",
    "AI_REVIEWER_SMTP_PORT",
    "AI_REVIEWER_SMTP_USERNAME",
    "AI_REVIEWER_SMTP_PASSWORD",
    "AI_REVIEWER_SMTP_FROM",
)


class MissingHttpConfiguration(Exception):
    """HTTP process cannot start without required configuration."""


@dataclass(frozen=True)
class HttpEnvironment:
    """Validated environment for the HTTP review server."""

    database_url: str
    jwt_secret: str
    public_url: str
    smtp_host: str
    smtp_port: int
    smtp_username: str
    smtp_password: str
    smtp_from: str

    @classmethod
    def from_mapping(cls, environment: dict[str, str]) -> "HttpEnvironment":
        """
        Parse and validate required HTTP configuration keys.

        :param environment: mapping such as ``os.environ``

        :raises MissingHttpConfiguration: when a required value is missing or
            the SMTP port is invalid

        :return: validated configuration
        """
        missing = _missing_names(environment)
        if missing:
            joined = ", ".join(missing)
            raise MissingHttpConfiguration(f"missing {joined}")
        port_text = environment["AI_REVIEWER_SMTP_PORT"].strip()
        try:
            port = int(port_text)
        except ValueError as error:
            raise MissingHttpConfiguration(
                "invalid AI_REVIEWER_SMTP_PORT",
            ) from error
        if port < 1 or port > 65535:
            raise MissingHttpConfiguration("invalid AI_REVIEWER_SMTP_PORT")
        return cls(
            database_url=environment["AI_REVIEWER_DATABASE_URL"].strip(),
            jwt_secret=environment["AI_REVIEWER_JWT_SECRET"],
            public_url=_public_url(environment["AI_REVIEWER_PUBLIC_URL"]),
            smtp_host=environment["AI_REVIEWER_SMTP_HOST"],
            smtp_port=port,
            smtp_username=environment["AI_REVIEWER_SMTP_USERNAME"],
            smtp_password=environment["AI_REVIEWER_SMTP_PASSWORD"],
            smtp_from=environment["AI_REVIEWER_SMTP_FROM"],
        )

    def account_settings(self) -> AccountSettings:
        """
        Build account API settings from this environment.

        :return: settings for ``AccountApi``
        """
        return AccountSettings(
            database_url=self.database_url,
            jwt_secret=self.jwt_secret,
            public_url=self.public_url,
            smtp_host=self.smtp_host,
            smtp_port=self.smtp_port,
            smtp_username=self.smtp_username,
            smtp_password=self.smtp_password,
            smtp_from=self.smtp_from,
        )


def _missing_names(environment: dict[str, str]) -> list[str]:
    missing: list[str] = []
    for name in _REQUIRED_NAMES:
        value = environment.get(name)
        if value is None or not str(value).strip():
            missing.append(name)
    return missing


def _public_url(value: str) -> str:
    return value.strip().rstrip("/")