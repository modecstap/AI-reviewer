from ai_reviewer.users.paths import CONFIRM_PATH, RESET_PASSWORD_PATH


class AccountLetters:
    """SMTP subject and body text for account messages."""

    @classmethod
    def confirmation(cls, public_url: str, token: str) -> tuple[str, str]:
        """
        Build the email-confirmation letter.

        :param public_url: site base URL without a trailing slash
        :param token: raw urlsafe confirmation token

        :return: subject and body
        """
        subject = "Confirm your AI-Reviewer account"
        body = (
            "Open this link to confirm your account:\n"
            f"{public_url}{CONFIRM_PATH}?token={token}"
        )
        return subject, body

    @classmethod
    def reset(cls, token: str) -> tuple[str, str]:
        """
        Build the password-reset letter.

        :param token: raw urlsafe reset token

        :return: subject and body
        """
        subject = "Reset your AI-Reviewer password"
        body = (
            f"Use this token with POST {RESET_PASSWORD_PATH} "
            f"and your new password:\n{token}\n\n"
            "If you did not request a password reset, ignore this email."
        )
        return subject, body