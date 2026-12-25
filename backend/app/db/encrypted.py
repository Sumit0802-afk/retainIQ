from sqlalchemy import String
from sqlalchemy.types import TypeDecorator

from app.core.config import settings
from app.core.security import ENCRYPTED, decrypt, encrypt


class EncryptedText(TypeDecorator):
    """Encrypted in the database when DATA_ENCRYPTION_KEY is set. Values saved before that stay readable."""

    impl = String
    cache_ok = True

    def process_bind_param(self, value, dialect):
        key = settings.data_encryption_key.get_secret_value()
        return encrypt(value, key) if value is not None and key else value

    def process_result_value(self, value, dialect):
        return decrypt(value, settings.data_encryption_key.get_secret_value()) if value is not None and value.startswith(ENCRYPTED) else value
