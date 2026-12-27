"""AETHER-CA-027. In the convergence checkout, run python aether_ca027.py with NumPy.
The deterministic evidence JSON goes to stdout. No network or file writes.
"""
from collections import Counter, deque
import hashlib
import json
from math import lcm
from pathlib import Path

import numpy as np
from aether_ca026 import MODES, N, ORIGINS, TIMES, WIDTH, measure, require, transitions

REV = "08f3935b8dd24fe41bad928ccdb1bb7f050a3c6e"
BASE = "https://github.com/DavidWise01/convergence/blob/" + REV + "/"
SOURCE = "evidence/candidates/2026-12-26-aether-ca-026.json"
PINS = {SOURCE: "9b2e34ed9e289b32be1c2015bd16913fd20185d8",
        "aether_ca026.py": "5e0278568f479ff481ab939f9a2281752782a335",
        "aether_ca025.py": "a6ee489f81603028d7d28ee75a5bb56d493675d2"}
LATE = [1024, 4096, 1000000]


def inputs():
    for path, sha in PINS.items():
        raw = (Path(__file__).parent / path).read_bytes()
        require(hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest() == sha, path)
        if path == SOURCE:
            archive = json.loads(raw)
    rows = archive["observed_content"]["results"]
    require(len(rows) == 30 and archive["id"] == "AETHER-CA-026", "archive")
    return {(r["mode"], r["generation"]): r for r in rows}


def graph(step):
    # Strip vertices of indegree zero, then calculate each distance to a cycle.
    targets = step.tolist()
    degree = np.bincount(step, minlength=N).tolist()
    todo = deque(i for i, d in enumerate(degree) if not d)
    removed = []
    while todo:
        u = todo.popleft()
        removed.append(u)
        v = targets[u]
        degree[v] -= 1
        if degree[v] == 0:
            todo.append(v)
    depth = [0] * N
    for u in reversed(removed):
        depth[u] = 1 + depth[targets[u]]
    cycles = []
    for i in range(N):
        if not degree[i]:
            continue
        path = []
        u = i
        while degree[u]:
            require(degree[u] == 1, "residual degree")
            path.append(u)
            degree[u] = 0
            u = targets[u]
        require(u == i, "unclosed cycle")
        cycles.append(path)
    require(sum(map(len, cycles)) + len(removed) == N, "graph coverage")
    return max(depth), cycles


def summary(n):
    # n includes only occupied endpoints.
    q = WIDTH[n]
    peak = int(n.max())
    lengths = int(((q + 1) * n - (1 << q)).sum())
    return [len(n), peak, (peak - 1).bit_length(), lengths, int(np.maximum(n - 8192, 0).sum())]


def propagate(step):
    # Exact integer multiplicities. A repeated image set is a permutation domain.
    active = ORIGINS.copy()
    n = np.ones(N, dtype=np.int64)
    trace = []
    while True:
        require(n.sum() == N and n.min() > 0, "mass conservation")
        row = summary(n)
        if trace:
            prev = trace[-1]
            require(row[0] < prev[0] and row[1] >= prev[1] and row[2] >= prev[2]
                    and row[3] > prev[3] and row[4] >= prev[4], "merge monotonicity")
        trace.append(row)
        counts = np.zeros(N, dtype=np.int64)
        np.add.at(counts, step[active], n)
        occupied = np.flatnonzero(counts)
        if np.array_equal(active, occupied):
            require(np.array_equal(np.sort(counts[active]), np.sort(n)), "stable groups")
            final = np.zeros(N, dtype=np.int64)
            final[active] = n
            return trace, final
        active, n = occupied, counts[occupied]


def jump_table(step, limit):
    powers = [step]
    while 1 << len(powers) <= limit:
        powers.append(powers[-1][powers[-1]])
    return powers


def jump(powers, t):
    require(0 <= t < 1 << len(powers), "power range")
    end = ORIGINS.copy()
    for bit, p in enumerate(powers):
        if t & (1 << bit):
            end = p[end]
    return end


def run(mode, step, archive):
    depth, cycles = graph(step)
    trace, counts = propagate(step)
    require(depth == len(trace)-1, "graph depth vs last merge")
    recurrent = np.array([i for cycle in cycles for i in cycle])
    require(np.array_equal(np.sort(recurrent), np.flatnonzero(counts)), "cycle support")
    sizes = Counter(map(len, cycles))
    period = lcm(*sizes)
    # Least period of the vector of group sizes at named endpoints.
    mass_period = 1
    for cycle in cycles:
        v = counts[cycle].tolist()
        p = next(j for j in range(1, len(v)+1) if len(v)%j == 0 and v == v[j:]+v[:j])
        mass_period = lcm(mass_period, p)
    powers = jump_table(step, max(max(LATE), depth + period))
    first = jump(powers, depth)
    require(np.array_equal(np.bincount(first, minlength=N), counts), "endpoint counts")
    require(np.array_equal(first, jump(powers, depth+period)), "all seed trajectories recur")
    require(np.array_equal(counts, np.bincount(jump(powers, depth+mass_period), minlength=N)),
            "endpoint mass recurrence")
    fixed_at = next(t for t, row in enumerate(trace) if row[2] == trace[-1][2])
    peak_at = next(t for t, row in enumerate(trace) if row[1] == trace[-1][1])
    for t in set([fixed_at, peak_at, depth, max(0, depth-1), max(0, fixed_at-1)]):
        n = np.bincount(jump(powers, t), minlength=N)
        require(summary(n[n > 0]) == trace[t], "boundary replay")
    for t in TIMES:
        old = archive[mode, t]
        row = measure(mode, t, jump(powers,t), {"loss":old["conditional_entropy"],
                                              "H":18-old["conditional_entropy"],
                                              "distinct":old["distinct"], "max":old["largest_group"]})
        require(row == old, f"CA-026 replay {mode}, {t}")
    loss = float(counts[recurrent] @ np.log2(counts[recurrent]) / N)
    late = []
    for t in LATE:
        end = jump(powers, t)
        require(np.array_equal(np.sort(np.bincount(end, minlength=N)), np.sort(counts)),
                "long horizon sizes")
        r = measure(mode, t, end, dict(loss=loss, H=18-loss, distinct=trace[-1][0],
                                       max=trace[-1][1]))
        require([r["distinct"], r["largest_group"], r["fixed_bits"], r["prefix_total_bits"],
                 N-r["recoverable_by_budget"][13]] == trace[-1], "late recovery")
        late.append(dict(generation=t, recovered=N, seed_169_endpoint=int(end[169])))
    return dict(family=MODES[mode], fixed_at=fixed_at, largest_group_stable_at=peak_at,
                last_merge=depth, cycle_count=len(cycles), cycles_by_length=dict(sorted(sizes.items())),
                trajectory_period=period, endpoint_count_period=mass_period,
                final_entropy_loss=round(loss, 10), late_checks=late, trace=trace)


def main():
    archive = inputs()
    results = [run(i, step, archive) for i, step in enumerate(transitions())]
    require(len(results) == 5 and all(r["last_merge"] < min(LATE) for r in results), "coverage")
    record = dict(id="AETHER-CA-027", recorded_at="2026-12-26", observation_status="VERIFIED",
        submitted_source=BASE+SOURCE, source_identifiers=PINS, source_links=[BASE+p for p in PINS],
        retrieval_log=["Pinned CA-026 and both Python dependencies at "+REV+". Verified blob IDs."],
        related_records=["AETHER-CA-026"], ancestry_status="Synthetic continuation in convergence.",
        media_archived=False, states=N, checks=N*len(results)*len(LATE), fail=0,
        check_unit="one seed recovered by rank and prefix labels at one family and late generation",
        observed_content=dict(archive_rows_replayed=len(archive), graph_vertices=N*len(results),
            trace_columns=["endpoints","largest_group","fixed_bits","prefix_total_bits","uncovered_13"],
            trace_index="Generation starting at 0 through last merge inclusive. Repeat final row thereafter.",
            results=results),
        method=["Strip indegree-zero states and count cycle lengths. Separately propagate exact seed counts until the occupied set repeats.",
                "Confirm equal saturation times by both methods. Check the full trajectory period by composing powers of the transition.",
                "Replay CA-026. Decode every seed at 1024, 4096 and 1000000. Earlier checkpoint tests are excluded from checks."],
        claims=["Once the image set repeats, the next step permutes it. All group sizes then persist up to relabeling.",
                "The fixed budget depends on the largest group, while optimal mean binary prefix cost reflects every merge."],
        hypotheses=[], limitations=["Full uniform 18-bit population, fixed deterministic rules and known endpoint, generation and rule. Costs exclude the lookup table and endpoint.",
            "Zero last_merge denotes no merging. The trajectory period is the least common multiple across all cycles, not an individual seed period.",
            "Variation always toggles bit zero under the inherited tie rule. Results do not establish external historical provenance."])
    print(json.dumps(record, separators=(",",":"), allow_nan=False))


if __name__ == "__main__":
    main()
