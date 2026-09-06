"""
Security, hashing, and anonymization utilities for the SocialPulse Analytics Platform.
"""

import os
import re
import uuid
import hashlib
from typing import List, Dict, Any
from dotenv import load_dotenv

load_dotenv()

# Salt used for cryptographic hashing of user identifiers
HASH_SALT: str = os.getenv("HASH_SALT", "dev_salt_change_in_production_xyz789")

# Regex patterns for sanitization and anonymization
REGEX_PHONE: re.Pattern = re.compile(
    r"(\+?\d{1,3}[-.\s]?)?(\(?\d{3}\)?[-.\s]?)?\d{3}[-.\s]?\d{4}\b"
)
REGEX_EMAIL: re.Pattern = re.compile(
    r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+"
)
REGEX_URL: re.Pattern = re.compile(
    r"https?://\S+|www\.\S+"
)
REGEX_MENTION: re.Pattern = re.compile(
    r"@\w+"
)

# Prohibited sensitive keys that must not be stored in unencrypted raw collections
SENSITIVE_KEYS: set = {
    "password",
    "email",
    "phone",
    "ssn",
    "credit_card",
    "raw_user_id",
    "ip_address",
}


def hash_user_id(user_id: str) -> str:
    """
    Hash a user identifier using SHA-256 combined with a configured cryptographic salt.

    Args:
        user_id: Raw user identifier string.

    Returns:
        Hex-encoded SHA-256 hash string.

    Raises:
        ValueError: If user_id is empty or contains only whitespace.
    """
    if not user_id or not user_id.strip():
        raise ValueError("User ID cannot be empty or blank for hashing.")

    salted_input = f"{HASH_SALT}{user_id.strip()}".encode("utf-8")
    return hashlib.sha256(salted_input).hexdigest()


def hash_batch(user_ids: List[str]) -> List[str]:
    """
    Hash a list of user IDs sequentially.

    Args:
        user_ids: List of raw user identifier strings.

    Returns:
        List of hex-encoded SHA-256 hashed strings.
    """
    return [hash_user_id(uid) for uid in user_ids]


def anonymize_text(text: str) -> str:
    """
    Scrub personally identifiable information (PII) from text content.
    Removes phone numbers, email addresses, URLs, and normalizes @mentions.

    Args:
        text: Raw text to anonymize.

    Returns:
        Cleaned text string.
    """
    if not text:
        return ""

    cleaned = REGEX_PHONE.sub("", text)
    cleaned = REGEX_EMAIL.sub("", cleaned)
    cleaned = REGEX_URL.sub("", cleaned)
    cleaned = REGEX_MENTION.sub("@[user]", cleaned)
    # Condense redundant whitespace
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def is_safe_to_store(data: Dict[str, Any]) -> bool:
    """
    Verify that a dictionary does not contain sensitive personal data keys.

    Args:
        data: Arbitrary dictionary to inspect.

    Returns:
        True if no sensitive keys are present at the top level or nested dicts, False otherwise.
    """
    if not isinstance(data, dict):
        return True

    for key, value in data.items():
        if isinstance(key, str) and key.lower() in SENSITIVE_KEYS:
            return False
        if isinstance(value, dict):
            if not is_safe_to_store(value):
                return False
        elif isinstance(value, list):
            for item in value:
                if isinstance(item, dict) and not is_safe_to_store(item):
                    return False

    return True


def generate_record_id() -> str:
    """
    Generate a new random UUIDv4 string.

    Returns:
        Canonical UUID string.
    """
    return str(uuid.uuid4())


__all__ = [
    "HASH_SALT",
    "hash_user_id",
    "hash_batch",
    "anonymize_text",
    "is_safe_to_store",
    "generate_record_id",
]
