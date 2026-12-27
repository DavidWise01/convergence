"""AETHER-CA-025 | Run with Python 3 and NumPy. Writes the JSON record to stdout."""
import hashlib
import json
from pathlib import Path

import numpy as np

BITS = 18
N = 1 << BITS
SOURCE = "evidence/candidates/2026-12-26-aether-ca-024.json"
BLOB = "76c5389041f80fd3c24f76b23a6c8899dd078a29"
URL = "https://github.com/DavidWise01/convergence/blob/a3799a81bd1ba04a685336b7dae7a81a030d5ef9/" + SOURCE


def require(ok, message):
    if not ok:
        raise ValueError(message)


def swap2(v):
    return ((v << 1) | (v >> 1)) & 3


def control(s, reverse):
    # Depth label 0 denotes a single fixed-mask update, not the identity.
    x, y, mask = s & 63, (s >> 6) & 63, s >> 12
    if reverse:
        x ^= y & mask
        y ^= x & mask
    a, b, c = x & 3, (x >> 2) & 3, x >> 4
    d, e, f = y & 3, (y >> 2) & 3, y >> 4
    if reverse:
        e ^= swap2(d)
        f ^= swap2(e)
        d ^= swap2(f)
        a ^= swap2(c)
        c ^= swap2(b)
        b ^= swap2(a)
    else:
        b ^= swap2(a)
        c ^= swap2(b)
        a ^= swap2(c)
        d ^= swap2(f)
        f ^= swap2(e)
        e ^= swap2(d)
    x, y = a | b << 2 | c << 4, d | e << 2 | f << 4
    if not reverse:
        y ^= x & mask
        x ^= y & mask
    return x | y << 6 | mask << 12


def term(v, j):
    rot = ((v << 3) | (v >> 6)) & 511
    return ((v * v + rot + 73 * (j + 1)) ^ ((v * 157) >> 3)) & 511


def apply(s, depth, reverse=False):
    if depth == 0:
        return control(s, reverse)
    x, y = s & 511, s >> 9
    if reverse:
        for j in reversed(range(depth)):
            x, y = y ^ term(x, j), x
    else:
        for j in range(depth):
            x, y = y, x ^ term(y, j)
    return x | y << 9


def replay_counts(y):
    # Each pair in the original CA-024 census contributes once per input bit.
    for i in range(BITS):
        left, right = np.split(y.reshape(-1, 2 << i), 2, axis=1)
        delta = left ^ right
        yield [int(np.count_nonzero(delta & (1 << j))) for j in range(BITS)]


def qualify(s, row):
    k = row["rounds"]
    y = apply(s, k)
    x = apply(s, k, True)
    require(y.min() >= 0 and y.max() < N and x.min() >= 0 and x.max() < N,
            f"range at depth {k}")
    recovered = int(np.count_nonzero(apply(y, k, True) == s))
    replayed = int(np.count_nonzero(apply(x, k) == s))
    distinct = int(np.count_nonzero(np.bincount(y)))
    require(recovered == replayed == distinct == row["distinct"] == N,
            f"round trip at depth {k}")
    matrix = list(replay_counts(y))
    require(matrix == row["matrix"], f"CA-024 count mismatch at depth {k}")
    # Group uniformly weighted seeds by the b most significant output bits.
    # A global matrix is constant within each fixed map and adds no labels.
    for b in range(BITS + 1):
        sizes = np.bincount(y >> (BITS - b))
        require(len(sizes) == 1 << b and np.all(sizes == N >> b),
                f"group sizes at depth {k}, prefix {b}")
    sample = [0, 1, 169, 511, 512, 131071, 131072, N - 1]
    return dict(rounds=k, distinct=distinct, inverse_after_forward=recovered,
                forward_after_inverse=replayed, archived_cells_matched=BITS**2,
                prefix_widths_checked=BITS + 1, examples=[[i, int(y[i])] for i in sample])


def main():
    raw = (Path(__file__).resolve().parent / SOURCE).read_bytes()
    require(hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest() == BLOB,
            "CA-024 source blob changed. Use the pinned historical input.")
    prior = json.loads(raw)
    require(prior["id"] == "AETHER-CA-024" and
            [r["rounds"] for r in prior["results"]] == list(range(14)), "source layout")
    states = np.arange(N, dtype=np.int32)
    rows = [qualify(states, r) for r in prior["results"]]
    views = [dict(visible_high_bits=b, classes=1 << b, seeds_per_class=N >> b,
                  conditional_entropy_bits=BITS-b, mutual_information_bits=b)
             for b in range(BITS + 1)]
    checks = sum(r["inverse_after_forward"] + r["forward_after_inverse"] for r in rows)
    result = dict(
        id="AETHER-CA-025", recorded_at="2026-12-26", observation_status="VERIFIED",
        submitted_source=URL, source_identifiers={"git_blob": BLOB},
        source_links=[URL], related_records=[prior["id"]],
        retrieval_log=["Read the complete CA-024 JSON from GitHub and checked its Git blob ID."],
        ancestry_status="Synthetic continuation of CA-024 in the same repository.",
        media_archived=False, states=N, configurations=len(rows), checks=checks,
        check_unit="one composition on one state at one configuration", fail=0,
        observed_content={"archived_integer_cells_matched":sum(r["archived_cells_matched"] for r in rows),
                          "prefix_histograms_checked":sum(r["prefix_widths_checked"] for r in rows),
                          "results":rows, "uniform_seed_views":views},
        method="Enumerate all 18-bit states in both directions. Label 0 is one fixed-mask update. Labels 1 through 13 use the CA-024 recurrence. Count each high-bit prefix for every configuration.",
        claims=["Both compositions return every input for each implemented map.",
                "The global CA-024 matrix is identical for all seeds of a fixed map by definition.",
                "Under a uniform prior, observing b high output bits leaves 18 minus b bits of uncertainty."],
        hypotheses=[], limitations=[
            "The matrix describes the whole population. Seed-specific traces are outside this test.",
            "The prior record archives counts, not individual state pairs. Matching counts alone cannot uniquely identify an implementation.",
            "These are known synthetic maps. No external historical provenance is established."])
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
