"""Verify database connectivity for ProjectPulse AI."""

import json

from _bootstrap import ensure_repo_paths

ensure_repo_paths()

from app.database.session import check_database_connection, get_mysql_connection_params


def main() -> int:
    """Run database check and print JSON summary without credentials."""
    conn_params = get_mysql_connection_params()
    result = check_database_connection(include_error_details=True)
    payload = {
        "host": conn_params["host"],
        "port": conn_params["port"],
        "database_target": conn_params["database"],
        "user": conn_params["user"],
        **result,
    }
    print(json.dumps(payload, indent=2))
    return 0 if result["connected"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
