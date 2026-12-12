#!/usr/bin/env python3
"""BRACE v43: read-only SQLite audit snapshot, existing file only.
Never creates a database, executes a write transaction, or changes custody.
A source process restart is NOT a hardware power-loss test.
"""
import json
import sqlite3
import sys
from pathlib import Path

MAX_SIZE = 4 * 1024 * 1024

def main():
    if len(sys.argv) != 2:
        raise ValueError("expected one existing SQLite path")
    p = Path(sys.argv[1])
    if not p.is_file() or p.suffix != ".sqlite":
        raise ValueError("retained SQLite file missing")
    uri = p.resolve().as_uri() + "?mode=ro"
    con = sqlite3.connect(uri, uri=True, timeout=5)
    try:
        con.execute("PRAGMA query_only=ON")
        rows = con.execute("SELECT version,snapshot FROM state WHERE id=1").fetchall()
        if len(rows) != 1:
            raise ValueError("missing or competing retained database state")
        version, payload = rows[0]
        if not isinstance(version, int) or isinstance(version, bool) or version < 0:
            raise ValueError("invalid state version")
        if not isinstance(payload, str) or len(payload.encode("utf-8")) > MAX_SIZE:
            raise ValueError("snapshot invalid or over quota")
        state = json.loads(payload)
        print(json.dumps({"version": version, "snapshot": state},
                         separators=(",", ":"), sort_keys=True), flush=True)
    finally:
        con.close()

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("BRACE-V43 HOLD: " + str(exc), file=sys.stderr, flush=True)
        sys.exit(2)
