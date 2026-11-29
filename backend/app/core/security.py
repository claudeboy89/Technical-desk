from datetime import datetime, timedelta, timezone

from cryptography.fernet import Fernet
from jose import jwt
from passlib.context import CryptContext

from app.core.config import get_settings

_pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    return _pwd_context.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    return _pwd_context.verify(password, hashed)


def create_access_token(subject: str, expires_minutes: int | None = None) -> str:
    settings = get_settings()
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=expires_minutes or settings.access_token_expire_minutes
    )
    payload = {"sub": subject, "exp": expire}
    return jwt.encode(payload, settings.secret_key, algorithm=settings.algorithm)


def decode_access_token(token: str) -> dict:
    settings = get_settings()
    return jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])


def _fernet() -> Fernet:
    settings = get_settings()
    if not settings.credentials_encryption_key:
        raise RuntimeError(
            "CREDENTIALS_ENCRYPTION_KEY is not set. Operator session secrets "
            "cannot be stored without it."
        )
    return Fernet(settings.credentials_encryption_key.encode())


def encrypt_secret(plain_text: str) -> str:
    """Encrypt an operator credential/session token before persisting it.

    Never store operator passwords or tokens in plain text (section 12).
    """
    return _fernet().encrypt(plain_text.encode()).decode()


def decrypt_secret(cipher_text: str) -> str:
    return _fernet().decrypt(cipher_text.encode()).decode()
