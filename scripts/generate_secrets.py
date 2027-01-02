#!/usr/bin/env python3
"""Generate independent Axersa encryption and session secrets.

Run locally and store the output only in a private environment/secret manager.
Never commit generated values or paste them into issues, PRs, screenshots, or logs.
"""
from __future__ import annotations

import secrets

from cryptography.fernet import Fernet


def main() -> None:
    print("# Store these values in Codespaces Secrets or your deployment secret manager.")
    print("AXERSA_DATA_ENCRYPTION_KEY=" + Fernet.generate_key().decode("ascii"))
    print("AXERSA_TOKEN_ENCRYPTION_KEY=" + Fernet.generate_key().decode("ascii"))
    print("AXERSA_SESSION_SECRET=" + secrets.token_urlsafe(48))
    print("# Generate the password hash separately with: python scripts/hash_password.py")


if __name__ == "__main__":
    main()
