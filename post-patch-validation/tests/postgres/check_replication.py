#!/usr/bin/env python3
"""Check PostgreSQL streaming replication lag."""
import json
import os

HOST = os.environ.get("TEST_HOST", "localhost")
PORT = int(os.environ.get("TEST_PORT", "5432"))
USER = os.environ.get("TEST_USER", "postgres")
PASSWORD = os.environ.get("TEST_PASSWORD", "")
WARN_LAG_MB = float(os.environ.get("TEST_WARN_LAG_MB", "100"))

try:
    import psycopg2

    dsn = f"host={HOST} port={PORT} dbname=postgres user={USER} connect_timeout=10"
    if PASSWORD:
        dsn += f" password={PASSWORD}"

    conn = psycopg2.connect(dsn)
    cur = conn.cursor()

    # Check if this is a primary with standbys
    cur.execute("SELECT count(*) FROM pg_stat_replication")
    standby_count = cur.fetchone()[0]

    if standby_count == 0:
        # Check if this is a standby itself
        cur.execute("SELECT pg_is_in_recovery()")
        is_standby = cur.fetchone()[0]

        if is_standby:
            cur.execute("""
                SELECT
                    CASE WHEN pg_last_wal_receive_lsn() = pg_last_wal_replay_lsn()
                    THEN 0
                    ELSE EXTRACT(EPOCH FROM now() - pg_last_xact_replay_timestamp())
                    END AS lag_seconds,
                    pg_last_wal_receive_lsn(),
                    pg_last_wal_replay_lsn()
            """)
            row = cur.fetchone()
            lag_s = float(row[0]) if row[0] else 0
            status = "WARN" if lag_s > 60 else "PASS"
            message = f"Standby replication lag: {lag_s:.1f} seconds"
            details = {"role": "standby", "lag_seconds": lag_s}
        else:
            status  = "PASS"
            message = "No standbys configured — single-server deployment"
            details = {"role": "primary", "standbys": 0}
    else:
        cur.execute("""
            SELECT application_name, state, client_addr,
                   ROUND(pg_wal_lsn_diff(pg_current_wal_lsn(), sent_lsn) / 1024 / 1024, 2) AS send_lag_mb,
                   ROUND(pg_wal_lsn_diff(sent_lsn, replay_lsn) / 1024 / 1024, 2) AS replay_lag_mb
            FROM pg_stat_replication
        """)
        standbys = [
            {
                "application": r[0], "state": r[1], "client": str(r[2]),
                "send_lag_mb": float(r[3] or 0), "replay_lag_mb": float(r[4] or 0),
            }
            for r in cur.fetchall()
        ]
        lagging = [s for s in standbys if s["replay_lag_mb"] > WARN_LAG_MB]
        status  = "WARN" if lagging else "PASS"
        message = (
            f"All {len(standbys)} standby(s) in sync"
            if not lagging
            else f"{len(lagging)} standby(s) lagging > {WARN_LAG_MB} MB: {', '.join(s['application'] for s in lagging)}"
        )
        details = {"role": "primary", "standbys": standbys}

    cur.close()
    conn.close()

    print(json.dumps({
        "test": "Replication Lag",
        "status": status,
        "message": message,
        "details": details,
    }, indent=2))

except ImportError:
    print(json.dumps({
        "test": "Replication Lag",
        "status": "WARN",
        "message": "psycopg2 not installed — pip install psycopg2-binary",
        "details": {},
    }, indent=2))
except Exception as exc:
    print(json.dumps({
        "test": "Replication Lag",
        "status": "FAIL",
        "message": f"Failed to check replication on {HOST}:{PORT}: {exc}",
        "details": {},
    }, indent=2))
