#!/usr/bin/env python3
"""Test PostgreSQL connection and run a basic query."""
import json
import os

HOST = os.environ.get("TEST_HOST", "localhost")
PORT = int(os.environ.get("TEST_PORT", "5432"))
DBNAME = os.environ.get("TEST_DBNAME", "postgres")
USER = os.environ.get("TEST_USER", "postgres")
PASSWORD = os.environ.get("TEST_PASSWORD", "")

try:
    import psycopg2

    dsn_parts = f"host={HOST} port={PORT} dbname={DBNAME} user={USER} connect_timeout=10"
    if PASSWORD:
        dsn_parts += f" password={PASSWORD}"

    conn = psycopg2.connect(dsn_parts)
    cur = conn.cursor()

    cur.execute("SELECT version(), current_database(), pg_postmaster_start_time()")
    row = cur.fetchone()
    version  = row[0].split(",")[0].strip()
    database = row[1]
    start_time = str(row[2])

    cur.execute("SELECT count(*) FROM pg_stat_activity")
    active_conn = cur.fetchone()[0]

    cur.close()
    conn.close()

    print(json.dumps({
        "test": "Database Connection",
        "status": "PASS",
        "message": f"Connected to '{DBNAME}' on {HOST}:{PORT} successfully",
        "details": {
            "version":          version,
            "database":         database,
            "postmaster_start": start_time,
            "active_connections": active_conn,
        },
    }, indent=2))

except ImportError:
    print(json.dumps({
        "test": "Database Connection",
        "status": "WARN",
        "message": "psycopg2 not installed — cannot test PostgreSQL connection (pip install psycopg2-binary)",
        "details": {},
    }, indent=2))
except Exception as exc:
    print(json.dumps({
        "test": "Database Connection",
        "status": "FAIL",
        "message": f"Cannot connect to PostgreSQL on {HOST}:{PORT}: {exc}",
        "details": {"host": HOST, "port": PORT, "dbname": DBNAME, "user": USER},
    }, indent=2))
