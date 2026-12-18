"""Reset an EduFlow admin password.

    python scripts/set_admin_password.py <username> <new-password>
"""
import os
import sqlite3
import sys

import bcrypt

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.getenv("SQLITE_PATH") or os.path.join(BASE_DIR, "school.db")


def main():
    if len(sys.argv) != 3:
        print(__doc__.strip())
        return 2
    username, password = sys.argv[1], sys.argv[2]
    if len(password) < 8:
        print("Use at least 8 characters.")
        return 2
    if not os.path.exists(DB_PATH):
        print(f"Database not found: {DB_PATH}")
        return 1
    hashed = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
    conn = sqlite3.connect(DB_PATH)
    try:
        cur = conn.execute(
            "UPDATE users SET password_hash = ?, must_change_password = 0 "
            "WHERE username = ? AND role = 'admin'",
            (hashed, username),
        )
        conn.commit()
    finally:
        conn.close()
    if cur.rowcount != 1:
        print(f"No admin account named {username!r}.")
        return 1
    print(f"Password updated for {username}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
