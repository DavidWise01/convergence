#!/usr/bin/env python3
"""BRACE v15: transactional SQLite CAS protocol, JSON over stdin/stdout.
A single command opens and closes its own process/connection.
SQLite WAL + synchronous=FULL, BEGIN IMMEDIATE for CAS.
Hard exits simulate process termination, not electrical power removal.
"""
import json
import os
import sqlite3
import sys
from pathlib import Path

MAX_BYTES = 4 * 1024 * 1024


def emit(value):
    sys.stdout.write(json.dumps(value, separators=(",", ":"), sort_keys=True) + "\n")
    sys.stdout.flush()


def transact(path, req):
    path = Path(path)
    if not path.parent.exists():
        raise ValueError("database parent missing")
    con = sqlite3.connect(str(path), timeout=5, isolation_level=None)
    try:
        con.execute("PRAGMA journal_mode=WAL")
        con.execute("PRAGMA synchronous=FULL")
        con.execute("PRAGMA busy_timeout=5000")
        con.execute("CREATE TABLE IF NOT EXISTS state (id INTEGER PRIMARY KEY CHECK(id=1), version INTEGER NOT NULL, snapshot TEXT NOT NULL)")
        con.execute("INSERT OR IGNORE INTO state VALUES (1,0,?)",
                    (json.dumps({"trustedTip": None, "records": [], "maxRecords": 1311}, sort_keys=True, separators=(",", ":")),))
        op = req["op"]
        if op == "read":
            row = con.execute("SELECT version,snapshot FROM state WHERE id=1").fetchone()
            return {"version": row[0], "snapshot": json.loads(row[1])}
        if op not in ("cas", "crash_before_commit", "crash_after_commit"):
            raise ValueError("unknown operation")
        version = req["version"]
        snapshot = req["snapshot"]
        if not isinstance(version, int) or isinstance(version, bool) or version < 0:
            raise ValueError("invalid expected version")
        if not isinstance(snapshot, dict) or set(snapshot) != {"trustedTip", "records", "maxRecords"}:
            raise ValueError("invalid snapshot")
        encoded = json.dumps(snapshot, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        if len(encoded.encode("utf-8")) > MAX_BYTES:
            raise ValueError("snapshot over quota")
        con.execute("BEGIN IMMEDIATE")
        row = con.execute("SELECT version FROM state WHERE id=1").fetchone()
        if row[0] != version:
            con.execute("ROLLBACK")
            return {"won": False}
        con.execute("UPDATE state SET version=?, snapshot=? WHERE id=1", (version+1, encoded))
        if op == "crash_before_commit":
            os._exit(78)
        con.execute("COMMIT")
        if op == "crash_after_commit":
            os._exit(77)
        return {"won": True}
    finally:
        con.close()


def main():
    if len(sys.argv) != 2:
        raise ValueError("usage: sqlite_cas_v15.py /path/to/store.sqlite")
    data = sys.stdin.buffer.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("request over quota")
    req = json.loads(data)
    if not isinstance(req, dict) or "op" not in req:
        raise ValueError("invalid request")
    emit(transact(sys.argv[1], req))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        sys.stderr.write("BRACE-V15 HOLD: " + str(exc) + "\n")
        sys.exit(2)
