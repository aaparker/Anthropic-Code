#!/usr/bin/env python3
"""List PostgreSQL databases and verify they are accessible."""
import json
import os

HOST = os.environ.get("TEST_HOST", "localhost")
PORT = int(os.environ.get("TEST_PORT", "5432"))
USER = os.environ.get("TEST_USER", "postgres")
PASSWORD = os.environ.get("TEST_PASSWORD", "")

try:
    import psycopg2

    dsn = f"host={HOST} port={PORT} dbname=postgres user={USER} connect_timeout=10"
    if PASSWORD:
        dsn += f" password={PASSWORD}"

    conn = psycopg2.connect(dsn)
    cur = conn.cursor()

    cur.execute("""
        SELECT datname,
               pg_database_size(datname) AS size_bytes,
               datallowconn,
               datistemplate
        FROM pg_database
        WHERE datistemplate = false
        ORDER BY datname
    """)
    rows = cur.fetchall()
    cur.close()
    conn.close()

    databases = [
        {
            "name":        r[0],
            "size_mb":     round(r[1] / 1e6, 2) if r[1] else 0,
            "allow_conn":  r[2],
        }
        for r in rows
    ]

    inaccessible = [d for d in databases if not d["allow_conn"]]
    status = "WARN" if inaccessible else "PASS"
    message = (
        f"All {len(databases)} database(s) accessible on {HOST}:{PORT}"
        if not inaccessible
        else f"{len(inaccessible)} database(s) not allowing connections: {', '.join(d['name'] for d in inaccessible)}"
    )

    print(json.dumps({
        "test": "Database Availability",
        "status": status,
        "message": message,
        "details": {"databases": databases},
    }, indent=2))

except ImportError:
    print(json.dumps({
        "test": "Database Availability",
        "status": "WARN",
        "message": "psycopg2 not installed — pip install psycopg2-binary",
        "details": {},
    }, indent=2))
except Exception as exc:
    print(json.dumps({
        "test": "Database Availability",
        "status": "FAIL",
        "message": f"Failed to list databases on {HOST}:{PORT}: {exc}",
        "details": {},
    }, indent=2))
