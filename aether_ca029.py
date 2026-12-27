"""AETHER-CA-029. Run python aether_ca029.py in the convergence checkout with NumPy.
Writes deterministic JSON to stdout. No network or file writes.
"""
import hashlib
import json
from math import gcd, isqrt, lcm
from pathlib import Path

import numpy as np
from aether_ca027 import MODES, N, ORIGINS, graph, jump, jump_table, require, transitions

REV = "bafc4ec242911277327b052ab1e2adb277c0c953"
BASE = "https://github.com/DavidWise01/convergence/blob/" + REV + "/"
PINS = {
    "evidence/candidates/2026-12-26-aether-ca-028.json": "a018c912188e9d9ce4737b1625137273a1c4e2f1",
    "evidence/candidates/2026-12-26-aether-ca-027.json": "9bab1b7cbdc5453102ded8627e0414b8d4581e41",
    "aether_ca027.py": "9ee73122d0ca72d79884c3ab16b7b83eb8a87f7c",
    "aether_ca026.py": "5e0278568f479ff481ab939f9a2281752782a335",
    "aether_ca025.py": "a6ee489f81603028d7d28ee75a5bb56d493675d2",
}
CLOCKS = [2, 3, 6, 9, 12, 24, 360]
TEST_TIMES = [0, 1, 256, 1024, 1000000]


def archive():
    previous = []
    for path, sha in PINS.items():
        raw = (Path(__file__).parent / path).read_bytes()
        require(hashlib.sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest() == sha, path)
        if path.endswith(".json"):
            rows = json.loads(raw)["observed_content"]["results"]
            require([r["family"] for r in rows] == MODES, "family order")
            previous.append(rows)
    return previous


def divisors(n):
    return sorted({k for i in range(1, isqrt(n)+1) if n % i == 0 for k in (i, n//i)})


def width(n):
    return (int(n)-1).bit_length()


def audit(step, old, saturation):
    depth, cycles = graph(step)
    period = lcm(*set(map(len, cycles)))
    require((depth, period) == (saturation["last_merge"], saturation["trajectory_period"]),
            "CA-027 mismatch")
    powers = jump_table(step, max(max(TEST_TIMES), depth+period))
    snapshots = [jump(powers, t) for t in TEST_TIMES]
    late = jump(powers, depth)
    mass = np.bincount(late, minlength=N)
    exact = int(mass.max())
    require(exact == old["known_max"], "timed mismatch")

    # Coordinates of each seed after D steps. Every step advances the coordinate
    # by one, including when the endpoint itself has not yet reached a cycle.
    phase = np.zeros(N, np.int32)
    root = np.full(N, -1, np.int32)
    length = np.zeros(N, np.int32)
    by_length = {}
    for c in cycles:
        phase[c] = np.arange(len(c))
        root[c], length[c] = c[0], len(c)
        by_length.setdefault(len(c), []).append(c)
    phi, basin, L = phase[late], root[late], length[late]
    require(np.all(basin >= 0) and np.array_equal(basin[step], basin), "basin")
    require(np.array_equal(phi[step], (phi+1) % L), "phase advance")
    # For a cycle of length n, a reading modulo m distinguishes gcd(n,m)
    # phase classes. Rotating endpoint or reading permutes these classes.
    peaks = {}
    for n, paths in by_length.items():
        blocks = mass[np.asarray(paths)]
        for g in divisors(n):
            merged = blocks.reshape(len(paths), n//g, g).sum(axis=1)
            j, r = np.unravel_index(merged.argmax(), merged.shape)
            peaks[n, g] = (int(merged[j,r]), n, paths[j][r])

    def peak(m):
        return max(peaks[n, gcd(n,m)] for n in by_length)

    require(peak(1)[0] == old["clockless_max"] and peak(period)[0] == exact, "limits")
    # gcd(n,m)=gcd(n,gcd(m,P)) for all cycle lengths n dividing P.
    # Replacing any m by gcd(m,P) never increases its size or changes its peak.
    ds = divisors(period)
    minimum = next(m for m in ds if width(peak(m)[0]) == width(exact))
    peak_minimum = next(m for m in ds if peak(m)[0] == exact)
    results = []
    # Disjoint integer ranges per basin, independent of the cycle vertex IDs.
    start = np.zeros(N, np.int32)
    offset = 0
    for c in cycles:
        start[c[0]] = offset
        offset += len(c)
    origin = start[basin]
    for m in CLOCKS:
        maximum, n, witness = peak(m)
        g = np.gcd(L, m)
        key = origin + phi % g
        sizes = np.bincount(key, minlength=N)
        require(int(sizes.max()) == maximum, "folded peak vs direct grouping")
        order = np.argsort(key, kind="stable").astype(np.int32)
        offsets = (sizes.cumsum()-sizes).astype(np.int32)
        rank = np.empty(N, np.int32)
        rank[order] = ORIGINS-offsets[key[order]]
        require(int(rank.max()) == maximum-1, "rank bound")
        for t, end in zip(TEST_TIMES, snapshots):
            # The decoder sees only the endpoint, the rank label and t mod m.
            recovered_key = origin[end] + (phi[end] - (t % m)) % g[end]
            require(np.array_equal(order[offsets[recovered_key]+rank], ORIGINS), "decoding")
        # Independently count all seeds reaching the witness at D + k*m
        # over one orbit of its m-step rotation.
        hit = np.zeros(N, dtype=bool)
        c = next(c for c in cycles if c[0] == root[witness])
        j = int(phase[witness])
        for k in range(n//gcd(n,m)):
            hit |= late == c[(j-k*m) % n]
        require(int(hit.sum()) == maximum, "maximum witness")
        results.append(dict(modulus=m, worst_seeds=maximum, label_bits=width(maximum),
                            bits_saved=width(peak(1)[0])-width(maximum),
                            witness_endpoint=witness, witness_reading=depth % m,
                            cycle_length=n, phases_resolved=gcd(n,m)))
    # A transient seed and a cycle seed show why no pure modulus can be
    # exact for all times when there are merges. Take a positive multiple
    # of both m and P, at least D. It has the same reading as generation 0.
    example = None
    if depth:
        s = int(np.flatnonzero(length == 0)[0])
        t = ((depth+period-1)//period)*period
        y = int(jump(powers,t)[s])
        require(s != y and length[y] > 0, "transient witness")
        example = dict(seed=s, endpoint=y, first_test_multiple=t)
    return dict(family=old["family"], last_merge=depth, period=period,
                known_max=exact, known_bits=width(exact), clockless_max=peak(1)[0],
                clockless_bits=width(peak(1)[0]), divisors_checked=len(ds),
                minimum_for_width=minimum, minimum_for_peak=peak_minimum,
                minimum_for_late_sets=period, minimum_for_all_sets=None if depth else period,
                transient_witness=example, clocks=results,
                peak_by_period_divisor=[[m,peak(m)[0]] for m in ds])


def main():
    old, saturation = archive()
    rows = [audit(step, old[i], saturation[i]) for i, step in enumerate(transitions())]
    record = dict(id="AETHER-CA-029", recorded_at="2026-12-27", observation_status="VERIFIED",
        submitted_source=BASE+next(iter(PINS)), source_links=[BASE+p for p in PINS],
        source_identifiers=PINS, related_records=["AETHER-CA-028","AETHER-CA-027"],
        retrieval_log=["Read and verified all five repository blobs at "+REV+"."],
        ancestry_status="Synthetic continuation in convergence.", media_archived=False,
        states=N, checks=N*len(rows)*len(CLOCKS)*len(TEST_TIMES), fail=0,
        check_unit="one seed recovered using endpoint, modular reading and rank at one rule, modulus and test generation",
        observed_content=dict(test_times=TEST_TIMES, moduli=CLOCKS, results=rows),
        method=["Allow all integer generations from zero. At each endpoint and reading count distinct seeds, not visits.",
                "At the last merge D, index each seed by basin and cycle position. On a length L cycle, positions equal modulo gcd(L,m) are indistinguishable for a suitable endpoint and clock reading.",
                "A transient observation is bounded by its eventual phase class. A cycle endpoint realizes the bound by rotation at times D+k*m.",
                "For each clock, check the maximum independently by visiting the witness rotation. Verify the static rank decoder for all seeds at the listed test times.",
                "Search every divisor of the cycle length LCM P. Clock m has the same worst count as gcd(m,P). Peak rows are [divisor, maximum]."],
        claims=["A pure modular clock reproduces exact candidate sets after the last merge precisely when its modulus is a multiple of P.",
                "With transient states, no pure modulus reproduces all exact sets from time zero. Generation zero and sufficiently late multiples of both P and m share a reading."],
        hypotheses=[], limitations=["Rule, endpoint and reading are supplied. Label widths exclude clock storage, endpoints and tables.",
            "Matching the maximum number of candidates or label bits need not match individual candidate sets.",
            "No prior on time, elapsed lap count or external provenance is inferred. Variation uses the inherited bit-zero tie rule."])
    print(json.dumps(record, indent=2))


if __name__ == "__main__":
    main()
