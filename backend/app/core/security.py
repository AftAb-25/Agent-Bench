"""Security helpers: Fernet API key encryption, key masking, and upload validation."""

import base64
import hashlib
import os
import re
from pathlib import Path
from typing import Optional

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import get_settings

PDF_MAGIC_BYTES = b"%PDF-"
SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._\-]")


def _derive_fernet_key(secret_key: str) -> bytes:
    digest = hashlib.sha256(secret_key.encode("utf-8")).digest()
    return base64.urlsafe_b64encode(digest)


def _get_fernet() -> Fernet:
    settings = get_settings()
    return Fernet(_derive_fernet_key(settings.SECRET_KEY))


def encrypt_api_key(plain_key: str) -> str:
    if not plain_key:
        return ""
    return _get_fernet().encrypt(plain_key.encode("utf-8")).decode("utf-8")


def decrypt_api_key(encrypted_key: Optional[str]) -> Optional[str]:
    if not encrypted_key:
        return None
    try:
        return _get_fernet().decrypt(encrypted_key.encode("utf-8")).decode("utf-8")
    except InvalidToken:
        return None


def mask_api_key(plain_key: Optional[str]) -> Optional[str]:
    if not plain_key:
        return None
    trimmed = plain_key.strip()
    if len(trimmed) <= 8:
        return "***"
    return f"{trimmed[:4]}...{trimmed[-4:]}"


def resolve_provider_api_key(
    encrypted_key: Optional[str],
    env_var_name: Optional[str],
) -> Optional[str]:
    """Resolve API key from encrypted DB value first, then environment variable."""
    decrypted = decrypt_api_key(encrypted_key)
    if decrypted and decrypted.strip():
        return decrypted.strip()
    if env_var_name:
        env_val = os.getenv(env_var_name, "").strip()
        if env_val:
            return env_val
        settings = get_settings()
        setting_val = getattr(settings, env_var_name, "")
        if isinstance(setting_val, str) and setting_val.strip():
            return setting_val.strip()
    return None


def sanitize_filename(filename: str) -> str:
    base = Path(filename).name
    cleaned = SAFE_FILENAME_RE.sub("_", base)
    return cleaned or "document.pdf"


def validate_pdf_upload(filename: str, content: bytes, max_size_bytes: int) -> None:
    if not filename or not filename.lower().endswith(".pdf"):
        raise ValueError("Only PDF files (.pdf) are allowed.")
    if len(content) == 0:
        raise ValueError("Uploaded file is empty.")
    if len(content) > max_size_bytes:
        max_mb = max_size_bytes // (1024 * 1024)
        raise ValueError(f"File exceeds maximum allowed size of {max_mb} MB.")
    if not content.startswith(PDF_MAGIC_BYTES):
        raise ValueError("Invalid PDF file signature. File must start with %PDF-.")
