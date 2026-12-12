#!/usr/bin/env python3
"""BRACE v46: atomic two-challenge SQLite consumption.
SQLite WAL+FULL and IMMEDIATE transaction; caller must pin expected tip
outside this database. This is process durability, not physical independence.
"""
import hashlib
import json
import sqlite3
import sys
from pathlib import Path

H = "0123456789abcdef"
MAX = 1311

def sha(x):
    return hashlib.sha256(x.encode("utf-8")).hexdigest()

def canonical(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"), ensure_ascii=False)

def digest(x):
    return isinstance(x, str) and len(x) == 64 and all(c in H for c in x)

def validate(req):
    if not isinstance(req, dict) or set(req) != {"expectedTip", "challenges", "sourceDigest"}:
        raise ValueError("invalid admission request")
    if req["expectedTip"] is not None and not digest(req["expectedTip"]):
        raise ValueError("invalid independently pinned registry tip")
    if not digest(req["sourceDigest"]):
        raise ValueError("invalid signed source digest")
    cs = req["challenges"]
    if not isinstance(cs, dict) or set(cs) != {"source-a", "source-b"}:
        raise ValueError("exactly two source challenges required")
    for c in cs.values():
        if not isinstance(c, str) or len(c) < 16 or len(c) > 128:
            raise ValueError("invalid challenge")
    if cs["source-a"] == cs["source-b"]:
        raise ValueError("reused caller challenge")
    return [sha(cs["source-a"]), sha(cs["source-b"])]

def inspect(rows):
    previous = None
    observed = set()
    for ix, (seq, tip, prior, a, b, source) in enumerate(rows, 1):
        if seq != ix or prior != previous or not all(map(digest, [tip, a, b, source])):
            raise ValueError("retained registry chain corrupted")
        if a in observed or b in observed or a == b:
            raise ValueError("retained challenge reused")
        observed.add(a)
        observed.add(b)
        body = {"domain": "BRACE/CONSUMED-CHALLENGES/v46", "seq": seq,
                "previous": prior, "sourceDigest": source, "challengeA": a,
                "challengeB": b}
        if sha(canonical(body)) != tip:
            raise ValueError("retained registry hash altered")
        previous = tip
    return previous, observed

def transact(path, req):
    if not path.parent.is_dir() or path.suffix != ".sqlite":
        raise ValueError("database parent or extension invalid")
    a, b = validate(req)
    con = sqlite3.connect(str(path), timeout=8, isolation_level=None)
    try:
        con.execute("PRAGMA journal_mode=WAL")
        con.execute("PRAGMA synchronous=FULL")
        con.execute("PRAGMA busy_timeout=8000")
        con.execute("BEGIN IMMEDIATE")
        con.execute("""CREATE TABLE IF NOT EXISTS consumed (
          seq INTEGER PRIMARY KEY, tip TEXT NOT NULL UNIQUE,
          previous TEXT, challenge_a TEXT NOT NULL UNIQUE,
          challenge_b TEXT NOT NULL UNIQUE, source_digest TEXT NOT NULL)""")
        rows = con.execute("SELECT seq,tip,previous,challenge_a,challenge_b,source_digest FROM consumed ORDER BY seq").fetchall()
        old_tip, consumed = inspect(rows)
        if old_tip != req["expectedTip"]:
            raise ValueError("caller trusted registry tip mismatch or rollback")
        if len(rows) >= MAX:
            raise ValueError("registry at capacity")
        if a in consumed or b in consumed:
            raise ValueError("one-use challenge already consumed")
        n = len(rows) + 1
        body = {"domain": "BRACE/CONSUMED-CHALLENGES/v46",
                "seq": n, "previous": old_tip,
                "sourceDigest": req["sourceDigest"],
                "challengeA": a, "challengeB": b}
        tip = sha(canonical(body))
        con.execute("INSERT INTO consumed VALUES (?,?,?,?,?,?)",
                    (n, tip, old_tip, a, b, req["sourceDigest"]))
        con.execute("COMMIT")
        return {"tip": tip, "previous": old_tip, "sequence": n,
                "consumedChallenges": 2}
    except Exception:
        if con.in_transaction:
            con.execute("ROLLBACK")
        raise
    finally:
        con.close()

def main():
    if len(sys.argv) != 2:
        raise ValueError("expected existing parent directory and SQLite filename")
    raw = sys.stdin.buffer.read(16385)
    if len(raw) > 16384:
        raise ValueError("request exceeds quota")
    result = transact(Path(sys.argv[1]), json.loads(raw))
    sys.stdout.write(canonical(result) + "\n")
    sys.stdout.flush()

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("BRACE-V46 HOLD: " + str(exc), file=sys.stderr, flush=True)
        sys.exit(2)
