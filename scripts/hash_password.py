#!/usr/bin/env python3
"""Create a PBKDF2 password hash for AXERSA_ADMIN_PASSWORD_HASH."""
from __future__ import annotations

import getpass

from axersa.auth import hash_password


def main() -> None:
    first = getpass.getpass("New Axersa admin password (12+ characters): ")
    second = getpass.getpass("Confirm password: ")
    if first != second:
        raise SystemExit("Passwords do not match.")
    print("\nSet this value as AXERSA_ADMIN_PASSWORD_HASH in your private environment:")
    print(hash_password(first))


if __name__ == "__main__":
    main()
