from dataclasses import dataclass


@dataclass(frozen=True)
class AccountSettings:
    """Configuration for the in-process account API."""

    database_url: str
    jwt_secret: str
    public_url: str
    smtp_host: str
    smtp_port: int
    smtp_username: str
    smtp_password: str
    smtp_from: str