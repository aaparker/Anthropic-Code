#!/usr/bin/env python3
"""Check PostgreSQL active connections vs max_connections."""
import json
import os

HOST = os.environ.get("TEST_HOST", "localhost")
PORT = int(os.environ.get("TEST_PORT", "5432"))
USER = os.environ.get("TEST_USER", "postgres")
PASSWORD = os.environ.get("TEST_PASSWORD", "")
WARN_PCT = int(os.environ.get("TEST_WARN_PCT", "80"))

try:
    import psycopg2

    dsn = f"host={HOST} port={PORT} dbname=postgres user={USER} connect_timeout=10"
    if PASSWORD:
        dsn += f" password={PASSWORD}"

    conn = psycopg2.connect(dsn)
    cur = conn.cursor()

    cur.execute("SHOW max_connections")
    max_conn = int(cur.fetchone()[0])

    cur.execute("""
        SELECT count(*) FILTER (WHERE state = 'active')  AS active,
               count(*) FILTER (WHERE state = 'idle')    AS idle,
               count(*) FILTER (WHERE state IS NOT NULL) AS total,
               count(*) FILTER (WHERE wait_event_type = 'Lock') AS waiting
        FROM pg_stat_activity
        WHERE backend_type = 'client backend'
    """)
    row = cur.fetchone()
    active, idle, total, waiting = int(row[0]), int(row[1]), int(row[2]), int(row[3])

    cur.execute("""
        SELECT datname, count(*) AS connections
        FROM pg_stat_activity
        WHERE backend_type = 'client backend'
        GROUP BY datname ORDER BY connections DESC LIMIT 10
    """)
    by_db = [{"database": r[0], "connections": r[1]} for r in cur.fetchall()]

    cur.close()
    conn.close()

    used_pct = round(total / max_conn * 100, 1) if max_conn > 0 else 0
    status   = "WARN" if used_pct >= WARN_PCT else "PASS"
    message  = (
        f"{total}/{max_conn} connections in use ({used_pct}%)"
        + (f" — {waiting} waiting on locks" if waiting > 0 else "")
    )

    print(json.dumps({
        "test": "Active Connections",
        "status": status,
        "message": message,
        "details": {
            "max_connections":  max_conn,
            "total":            total,
            "active":           active,
            "idle":             idle,
            "waiting_on_locks": waiting,
            "used_pct":         used_pct,
            "by_database":      by_db,
        },
    }, indent=2))

except ImportError:
    print(json.dumps({
        "test": "Active Connections",
        "status": "WARN",
        "message": "psycopg2 not installed — pip install psycopg2-binary",
        "details": {},
    }, indent=2))
except Exception as exc:
    print(json.dumps({
        "test": "Active Connections",
        "status": "FAIL",
        "message": f"Failed to check connections on {HOST}:{PORT}: {exc}",
        "details": {},
    }, indent=2))
