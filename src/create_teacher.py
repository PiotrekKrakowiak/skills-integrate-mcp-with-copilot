"""Assign a teacher password without storing plaintext credentials."""

import argparse
import getpass
import json
import os

from src.auth import TEACHERS_FILE, hash_password, load_teachers


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("username", help="Teacher username (case-sensitive)")
    args = parser.parse_args()
    if not args.username.strip() or len(args.username) > 100:
        parser.error("Username must contain between 1 and 100 characters.")

    password = getpass.getpass("Assigned password (12-1024 characters): ")
    if not 12 <= len(password) <= 1024:
        parser.error("Password must contain between 12 and 1024 characters.")
    if password != getpass.getpass("Confirm password: "):
        parser.error("Passwords do not match.")

    teachers = load_teachers() if TEACHERS_FILE.exists() else {}
    teachers[args.username] = hash_password(password)
    content = json.dumps(
        {username: record.model_dump() for username, record in teachers.items()},
        indent=2,
    )
    with open(
        TEACHERS_FILE, "w", encoding="utf-8",
        opener=lambda path, flags: os.open(path, flags, 0o600),
    ) as file:
        file.write(content + "\n")
    TEACHERS_FILE.chmod(0o600)
    print(f"Saved teacher {args.username!r}. Restart the server to revoke existing sessions.")


if __name__ == "__main__":
    main()
