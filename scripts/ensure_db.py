"""Create the configured MySQL database if it does not exist yet."""

import re

import pymysql

from _bootstrap import ensure_repo_paths

ensure_repo_paths()

from app.database.session import get_mysql_connection_params


def validate_db_identifier(name: str) -> str:
    """Validate SQL schema identifier against safe alphanumeric/underscore pattern."""
    if not re.fullmatch(r"[A-Za-z0-9_]+", name):
        raise ValueError(f"Invalid MySQL database identifier: {name!r}")
    return name


def main() -> int:
    """Connect to MySQL server and ensure target database exists with utf8mb4."""
    params = get_mysql_connection_params()
    db_name = validate_db_identifier(str(params["database"]))

    conn = pymysql.connect(
        host=params["host"],
        port=params["port"],
        user=params["user"],
        password=params["password"],
        charset="utf8mb4",
        autocommit=True,
    )
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                f"CREATE DATABASE IF NOT EXISTS `{db_name}` "
                "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
            cursor.execute("SELECT VERSION(), @@default_storage_engine")
            row = cursor.fetchone()
            print(f"Database '{db_name}' ready. MySQL version={row[0]}, engine={row[1]}")
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
