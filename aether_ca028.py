"""AETHER-CA-028. Run python aether_ca028.py with NumPy from the convergence checkout.
Write deterministic JSON to stdout. Uses the archived CA-025 through CA-027 modules.
"""
from collections import deque
from pathlib import Path
import hashlib
import json
import numpy as np
from aether_ca027 import MODES, N, ORIGINS, graph, jump, jump_table, require, transitions

REV = "f7db0dccc4af8c4717ba0a8c419494017062e619"
BASE = "https://github.com/DavidWise01/convergence/blob/" + REV + "/"
SOURCE = "evidence/candidates/2026-12-26-aether-ca-027.json"
PINS = {SOURCE: "9bab1b7cbdc5453102ded8627e0414b8d4581e41",
        "aether_ca027.py": "9ee73122d0ca72d79884c3ab16b7b83eb8a87f7c",
        "aether_ca026.py": "5e0278568f479ff481ab939f9a2281752782a335",
        "aether_ca025.py": "a6ee489f81603028d7d28ee75a5bb56d493675d2"}


def archive():
    for p, sha in PINS.items():
        data = (Path(__file__).parent / p).read_bytes()
        require(hashlib.sha1(f"blob {len(data)}\0".encode()+data).hexdigest() == sha, p)
        if p == SOURCE:
            previous = json.loads(data)
    require(previous["id"] == "AETHER-CA-027", "archive id")
    return previous["observed_content"]["results"]


def counts_by_tree(step, cycles):
    # Off a cycle the candidates form a reverse subtree including the root.
    # On a cycle all attached trees reach every vertex, regardless of phase.
    count = [1] * N
    degree = np.bincount(step, minlength=N).tolist()
    targets = step.tolist()
    queue = deque(i for i, d in enumerate(degree) if d == 0)
    while queue:
        i = queue.popleft()
        j = targets[i]
        count[j] += count[i]
        degree[j] -= 1
        if degree[j] == 0:
            queue.append(j)
    for cycle in cycles:
        total = sum(count[i] for i in cycle)
        for i in cycle:
            count[i] = total
    return np.array(count, dtype=np.int64)


def audit(step, prior):
    depth, cycles = graph(step)
    root = np.full(N, -1, np.int32)
    period = np.zeros(N, np.int32)
    for c in cycles:
        root[c], period[c] = min(c), len(c)
    powers = jump_table(step, max(depth, 1024))
    late = jump(powers, depth)
    group = root[late]
    require(np.all(group >= 0) and np.array_equal(group, group[step]), "basin partition")
    sizes = np.bincount(group, minlength=N)
    largest = int(sizes.max())
    sample = int(sizes.argmax())
    bits = (largest-1).bit_length()
    known = np.bincount(late, minlength=N)
    known_max = int(known.max())
    known_bits = (known_max-1).bit_length()
    require(depth == prior["last_merge"] and len(cycles) == prior["cycle_count"]
            and [int(np.count_nonzero(known)), known_max, known_bits] == prior["trace"][-1][:3],
            "CA-027 replay")
    expected = counts_by_tree(step, cycles)
    require(expected.max() == largest and np.all(expected <= sizes[group]), "maximum")
    require(np.all(expected[period>0] == sizes[group[period>0]]), "cycle equality")
    require(2**(bits-1) < largest <= 2**bits, "minimality")

    # The same label works throughout a seed's orbit. Rank by ascending seed ID
    # inside its basin, which the endpoint identifies without a timestamp.
    order = np.argsort(group, kind="stable").astype(np.int32)
    offsets = (sizes.cumsum()-sizes).astype(np.int32)
    label = np.empty(N, np.int32)
    label[order] = ORIGINS - offsets[group[order]]
    require(label.min() == 0 and label.max() == largest-1, "label range")

    # Independent forward census. Drop a seed after its first full cycle.
    active = ORIGINS.copy()
    endpoint = active.copy()
    left = np.zeros(N, np.int32)
    observed = np.zeros(N, np.int64)
    first = []
    checked = 0
    while active.size:
        require(len(first) < depth + int(period.max()), "walk length")
        decoded = order[offsets[group[endpoint]] + label[active]]
        require(np.array_equal(decoded, active), "clockless recovery")
        checked += int(active.size)
        observed += np.bincount(endpoint, minlength=N)
        first.append(int(np.count_nonzero(endpoint == sample)))
        left = np.where(left == 0, period[endpoint], left)
        keep = left != 1
        left = np.maximum(0, left[keep]-1)
        active, endpoint = active[keep], step[endpoint[keep]]
    require(np.array_equal(observed, expected) and checked == int(expected.sum()),
            "all endpoint counts")
    while first[-1] == 0:
        first.pop()
    require(sum(first) == largest, "first arrival total")
    length = int(period[sample])
    for t in sorted({0, 1, depth, 256, 1024}):
        exact = sum(first[t % length:min(t+1,len(first)):length])
        require(exact == int(np.count_nonzero(jump(powers,t) == sample)), "arrival phases")

    # Endpoint counts grouped by the local number of bits required.
    widths = np.ceil(np.log2(expected)).astype(int)
    hist = np.bincount(widths, minlength=19)
    require(hist.sum() == N and np.flatnonzero(hist)[-1] == bits, "width histogram")
    return dict(family=prior["family"], known_max=known_max, known_bits=known_bits,
                clockless_max=largest, clockless_bits=bits, additional_bits=bits-known_bits,
                endpoints_by_local_bits=hist.tolist(), unique_endpoints=int(hist[0]),
                pairs=checked, final_first_arrival=len_walk(expected, step, depth, period),
                sample_endpoint=sample, sample_cycle_length=length,
                sample_first_arrivals=first)


def len_walk(expected, step, depth, period):
    # Last first visit over all seeds is max(distance to cycle + cycle length - 1).
    x = ORIGINS.copy()
    dist = np.zeros(N, np.int32)
    for _ in range(depth):
        dist += period[x] == 0
        x = step[x]
    visits = dist + period[x]
    require(int(visits.sum()) == int(expected.sum()), "orbit lengths")
    return int(visits.max()) - 1


def main():
    prev = archive()
    require([r["family"] for r in prev] == MODES, "rule order")
    rows = [audit(step, old) for step, old in zip(transitions(), prev)]
    record = dict(id="AETHER-CA-028", recorded_at="2026-12-26", observation_status="VERIFIED",
        submitted_source=BASE+SOURCE, source_identifiers=PINS, source_links=[BASE+p for p in PINS],
        retrieval_log=["Read CA-027 and Python dependencies at "+REV+". Verified Git blob IDs."],
        related_records=["AETHER-CA-027"], ancestry_status="Synthetic continuation in convergence.",
        media_archived=False, states=N, checks=sum(r["pairs"] for r in rows), fail=0,
        check_unit="one distinct reachable (rule, seed, endpoint) triple decoded without time",
        observed_content=dict(endpoints_checked=N*len(rows), results=rows),
        method=["Allow any integer generation t >= 0. Count each seed once per endpoint including itself.",
                "Count reverse subtrees for transient endpoints and full basins for cyclic endpoints.",
                "Enumerate each forward orbit through one cycle. Verify the basin rank label at each distinct endpoint and cross-check all reverse counts.",
                "The label is the ascending seed rank within its basin. No clock is used for decoding.",
                "Known bits are the CA-027 worst fixed width with time supplied. Additional bits are the difference between the two global worst-case widths.",
                "Sample is the smallest cycle state in a largest basin. First-arrival array starts at t=0. Local width histogram spans 0 through 18 bits."],
        claims=["A cyclic endpoint can be reached by every seed in its basin. The largest basin sets the exact worst-case label width.",
                "A static rank within the basin suffices for every endpoint, including transient states."],
        hypotheses=[], limitations=["Recovery identifies the seed, not the generation or number of laps. No probability distribution over time is assumed.",
            "The observer knows the exact endpoint and deterministic rule. Costs exclude the endpoint, graph, lookup and computation.",
            "Variation always toggles bit zero under the inherited tie rule. No external provenance is inferred."])
    print(json.dumps(record, indent=2))


if __name__ == "__main__":
    main()
