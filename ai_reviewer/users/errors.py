class AccountError(Exception):
    """Expected failure in account rules or use cases."""


class InvalidEmail(AccountError):
    """Email does not match account format rules."""


class InvalidName(AccountError):
    """Display name does not match account format rules."""


class InvalidPassword(AccountError):
    """Password length is outside the allowed range."""


class EmailAlreadyRegistered(AccountError):
    """Another user already owns this email (case-insensitive)."""


class NameAlreadyTaken(AccountError):
    """Another user already owns this display name (case-insensitive)."""


class InvalidCredentials(AccountError):
    """Login email or password does not match a confirmed user."""


class EmailNotConfirmed(AccountError):
    """Password is correct but the account is not confirmed yet."""


class InvalidOrExpiredToken(AccountError):
    """Confirmation or reset token is missing, expired, or already used."""


class MailDeliveryFailed(AccountError):
    """SMTP could not deliver an account letter."""


class AuthenticationFailed(Exception):
    """Access JWT is valid but does not match a confirmed user row."""