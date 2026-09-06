"""
shared/security.py
------------------
Privacy and security utility functions.
Main purpose: hash user IDs so we NEVER store real identifiers.
"""

import hashlib
import re
import uuid
import os
from typing import List, Dict, Any
from dotenv import load_dotenv

load_dotenv()

# Salt makes hashes harder to reverse-engineer
HASH_SALT: str = os.getenv("HASH_SALT", "default_salt_change_me")


def hash_user_id(user_id: str) -> str:
    """
    Converts a real user ID into an anonymous hash.

    Example:
        real_id = "john_doe_123"
        hashed  = hash_user_id(real_id)
        # hashed = "a3f8c2..." (64 char hex string)

    This is one-way — you cannot recover the original ID.
    """
    if not user_id or not str(user_id).strip():
        raise ValueError("user_id cannot be empty")

    # Combine salt + user_id then hash with SHA-256
    salted = f"{HASH_SALT}{str(user_id).strip()}"
    return hashlib.sha256(salted.encode("utf-8")).hexdigest()


def hash_batch(user_ids: List[str]) -> List[str]:
    """
    Hash a list of user IDs at once.
    Skips any empty/None values gracefully.
    """
    results: List[str] = []
    for uid in user_ids:
        try:
            results.append(hash_user_id(uid))
        except ValueError:
            results.append("unknown_user")
    return results


def anonymize_text(text: str) -> str:
    """
    Removes personal info from text before storing.

    Removes: emails, phone numbers, URLs
    Masks:   @mentions → @[user]
    """
    if not text:
        return text

    # Remove email addresses
    text = re.sub(
        r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b',
        '[email]',
        text,
    )
    # Remove phone numbers (various formats)
    text = re.sub(
        r'(\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}',
        '[phone]',
        text,
    )
    # Remove URLs
    text = re.sub(
        r'https?://\S+|www\.\S+',
        '[url]',
        text,
    )
    # Mask @mentions (but keep the @ symbol for context)
    text = re.sub(r'@\w+', '@[user]', text)

    return text.strip()


def generate_record_id() -> str:
    """Generates a unique UUID string for database records."""
    return str(uuid.uuid4())


def is_pii_free(data: Dict[str, Any]) -> bool:
    """
    Checks that a dictionary doesn't contain obvious personal information field names.
    Returns True if safe to store.
    """
    # These field names should NEVER be stored in unencrypted collections
    forbidden_keys = {
        "password",
        "email",
        "phone",
        "ssn",
        "credit_card",
        "raw_user_id",
        "ip_address",
        "real_name",
        "home_address",
    }
    found = forbidden_keys.intersection(set(data.keys()))
    if found:
        return False
    return True


__all__ = [
    "HASH_SALT",
    "hash_user_id",
    "hash_batch",
    "anonymize_text",
    "generate_record_id",
    "is_pii_free",
]
