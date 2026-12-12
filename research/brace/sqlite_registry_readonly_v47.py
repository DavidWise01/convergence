#!/usr/bin/env python3
"""BRACE v47 read-only recovery of the v46 consumed-challenge registry.

The database is opened mode=ro, query_only=ON. No missing database creation.
This validates the complete journal; caller-held trusted tip/count are separate.
"""
import hashlib
import json
import sqlite3
import sys
from pathlib import Path

HEX = "0123456789abcdef"
MAX = 1311

def digest(x):
    return isinstance(x, str) and len(x) == 64 and all(c in HEX for c in x)

def canonical(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"), ensure_ascii=False)

def sha(x):
    return hashlib.sha256(x.encode("utf-8")).hexdigest()

def run(path):
    if not path.is_file() or path.suffix != ".sqlite":
        raise ValueError("existing SQLite registry file required")
    con = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True,
                          timeout=8, isolation_level=None)
    try:
        con.execute("PRAGMA query_only=ON")
        rows = con.execute(
            "SELECT seq,tip,previous,challenge_a,challenge_b,source_digest "
            "FROM consumed ORDER BY seq"
        ).fetchall()
        if not (1 <= len(rows) <= MAX):
            raise ValueError("missing or over-capacity challenge records")
        tip, used = None, set()
        for i, (seq, current, previous, a, b, source) in enumerate(rows, 1):
            if seq != i or previous != tip or not all(
                map(digest, [current, a, b, source])
            ):
                raise ValueError("corrupt challenge highwater succession")
            if a == b or a in used or b in used:
                raise ValueError("challenge replay in persisted registry")
            body = {"domain": "BRACE/CONSUMED-CHALLENGES/v46",
                    "seq": i, "previous": previous, "sourceDigest": source,
                    "challengeA": a, "challengeB": b}
            if current != sha(canonical(body)):
                raise ValueError("retained challenge receipt mutated")
            used.update((a, b))
            tip = current
        return {"trustedTip": tip, "recordCount": len(rows),
                "consumedChallengeCount": len(used)}
    finally:
        con.close()

if __name__ == "__main__":
    try:
        if len(sys.argv) != 2:
            raise ValueError("expected one existing SQLite registry path")
        print(canonical(run(Path(sys.argv[1]))), flush=True)
    except Exception as exc:
        print("BRACE-V47 HOLD: " + str(exc), file=sys.stderr, flush=True)
        sys.exit(2)
