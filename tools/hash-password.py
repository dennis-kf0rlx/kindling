#!/usr/bin/env python3
"""Print a bcrypt hash for deploy.json's system.root_password_hash.

OPNsense stores the root password as a bcrypt hash in config.xml.  Run this on
the machine that builds the installer, paste the printed line into
assets/deploy.json, and that password is in place on first boot.
"""
import getpass
import sys


def main() -> int:
    try:
        import bcrypt
    except ImportError:
        print("This helper needs the bcrypt package:", file=sys.stderr)
        print("  python -m pip install bcrypt", file=sys.stderr)
        return 1
    first = getpass.getpass("Password: ")
    if not first:
        print("empty password, nothing to do", file=sys.stderr)
        return 1
    if getpass.getpass("Again: ") != first:
        print("the two passwords differ", file=sys.stderr)
        return 1
    digest = bcrypt.hashpw(first.encode("utf-8"), bcrypt.gensalt(10)).decode()
    print("\nAdd this line inside the existing \"system\" block of\n"
          "assets/deploy.json (next to hostname and domain):\n")
    print(f'  "root_password_hash": "{digest}"')
    return 0


if __name__ == "__main__":
    sys.exit(main())
