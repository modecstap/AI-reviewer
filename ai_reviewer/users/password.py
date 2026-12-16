import hashlib
import secrets

from .errors import InvalidPassword

_SCRYPT_N = 16384
_SCRYPT_R = 8
_SCRYPT_P = 1
_SCRYPT_DKLEN = 32
_SCRYPT_SALT_BYTES = 16
_DUMMY_PASSWORD = "constant-timing-placeholder"
_dummy_hash: str | None = None


class Password:
    """Password length rules and scrypt sealing and verification."""

    @classmethod
    def seal(cls, raw: str) -> str:
        """
        Hash a password when length is allowed.

        :param raw: password as submitted (not trimmed)

        :raises InvalidPassword: when length is below 8 or above 256

        :return: scrypt storage string
        """
        if len(raw) < 8 or len(raw) > 256:
            raise InvalidPassword
        salt = secrets.token_bytes(_SCRYPT_SALT_BYTES)
        digest = cls._derive(raw, salt)
        return (
            f"scrypt${_SCRYPT_N}${_SCRYPT_R}${_SCRYPT_P}$"
            f"{salt.hex()}${digest.hex()}"
        )

    @classmethod
    def matches(cls, stored: str, raw: str) -> bool:
        """
        Check a candidate password against a stored scrypt string.

        :param stored: value from the user row
        :param raw: candidate password

        :return: whether the candidate matches
        """
        parts = stored.split("$")
        if len(parts) != 6 or parts[0] != "scrypt":
            return False
        try:
            n = int(parts[1])
            r = int(parts[2])
            p = int(parts[3])
            salt = bytes.fromhex(parts[4])
            expected = bytes.fromhex(parts[5])
        except ValueError:
            return False
        derived = hashlib.scrypt(
            raw.encode(),
            salt=salt,
            n=n,
            r=r,
            p=p,
            dklen=len(expected),
        )
        return secrets.compare_digest(derived, expected)

    @classmethod
    def burn_unknown(cls, raw: str) -> None:
        """
        Run one scrypt verify against a cached dummy hash.

        :param raw: candidate password (ignored for equality)
        """
        global _dummy_hash
        if _dummy_hash is None:
            _dummy_hash = cls.seal(_DUMMY_PASSWORD)
        cls.matches(_dummy_hash, raw)

    @staticmethod
    def _derive(raw: str, salt: bytes) -> bytes:
        """
        Derive a scrypt key with account parameters.

        :param raw: password
        :param salt: salt bytes

        :return: derived key
        """
        return hashlib.scrypt(
            raw.encode(),
            salt=salt,
            n=_SCRYPT_N,
            r=_SCRYPT_R,
            p=_SCRYPT_P,
            dklen=_SCRYPT_DKLEN,
        )