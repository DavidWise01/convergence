"""AETHER-CA-026. Run python aether_ca026.py from the checkout with NumPy installed.
Outputs the deterministic evidence record to stdout. Requires aether_ca025.py.
"""
import hashlib
import json
from pathlib import Path

import numpy as np
from aether_ca025 import N, replay_counts, require, swap2

ROOT = Path(__file__).resolve().parent
REV = '8dc6f741caeab830784667799a0b411084dda0fd'
REPO = 'https://github.com/DavidWise01/convergence/blob/' + REV + '/'
BLOBS = {
    'evidence/candidates/2026-12-26-aether-ca-022.json': '936aa26e66c0f2e23397154fbca8160c9a20d5c9',
    'evidence/candidates/2026-12-26-aether-ca-023.json': 'a93e795f58a0a9493f2774d72dc9024014b723a0',
    'aether_ca025.py': 'a6ee489f81603028d7d28ee75a5bb56d493675d2',
}
MODES = ['Differentiation', 'Assimilation', 'Continuity', 'Variation', 'Reversibility']
TIMES = [0, 1, 8, 32, 128, 256]
ORIGINS = np.arange(N, dtype=np.int32)
WIDTH = np.array([max(0, n - 1).bit_length() for n in range(N + 1)], dtype=np.int32)
POP = np.array([i.bit_count() for i in range(N)], dtype=np.int32)


def read_sources():
    records = []
    for name, oid in BLOBS.items():
        raw = (ROOT / name).read_bytes()
        require(hashlib.sha1(f'blob {len(raw)}\0'.encode() + raw).hexdigest() == oid, name)
        if name.endswith('.json'):
            records.append({(r['mode'], r['t']): r for r in json.loads(raw)['results']})
    return records


def transitions():
    s = ORIGINS
    a, b, c, d, e, f = [(s >> (2*j)) & 3 for j in range(6)]
    b ^= swap2(a)
    c ^= swap2(b)
    a ^= swap2(c)
    d ^= swap2(f)
    f ^= swap2(e)
    e ^= swap2(d)
    A, B = a | b << 2 | c << 4, d | e << 2 | f << 4
    # First optimum wins. The unchanged mask precedes ascending bit toggles.
    mask = (s >> 12) ^ np.array([0, 1, 2, 4, 8, 16, 32], dtype=np.int32)[:, None]
    y = B ^ (A & mask)
    x = A ^ (y & mask)
    out = x | y << 6 | mask << 12
    distance = POP[x ^ y]
    change = POP[out ^ s]
    return (out[distance.argmax(0), s], out[distance.argmin(0), s],
            out[change.argmin(0), s], out[1], out[0])


def decode(end, words, offsets, counts, order):
    # Read the first q-1 bits. Only long labels need the last bit.
    q = WIDTH[counts[end]]
    cut = (1 << q) - counts[end]
    first = words >> 1
    rank = np.where(first < cut, first, words - cut)
    used = np.where(q == 0, 0, q - (first < cut))
    require(np.all((rank >= 0) & (rank < counts[end])), 'invalid decoded rank')
    return order[offsets[end] + rank], used


def measure(mode, t, end, previous):
    counts = np.bincount(end, minlength=N)
    sizes = counts[counts > 0]
    largest = int(sizes.max())
    loss = float(sizes @ np.log2(sizes) / N)
    require((len(sizes), largest) == (previous['distinct'], previous['max']), 'CA-023 groups')
    require(abs(previous['loss']-loss) < 1e-8 and abs(previous['H']+loss-18) < 1e-8,
            'CA-023 entropy')
    # The decoder knows the rule, generation and final state. Both sides can
    # rebuild an ascending list of origins for each output by enumeration.
    order = np.argsort(end, kind='stable')
    offsets = counts.cumsum() - counts
    rank = np.empty(N, dtype=np.int32)
    rank[order] = ORIGINS - offsets[end[order]]
    q = WIDTH[counts[end]]
    m = (largest - 1).bit_length()
    require(np.all(rank < (1 << q)) and np.all(order[offsets[end]+rank] == ORIGINS),
            'indexed recovery')
    # A balanced binary prefix tree uses 2**q - n short labels per group.
    # Left-align short codewords with a spare bit, never stored in the payload.
    cut = (1 << q) - counts[end]
    short = rank < cut
    words = np.where(short, 2 * rank, rank + cut)
    lengths = q - short
    for padding in (0, 1):
        seeds, used = decode(end, words + padding * short, offsets, counts, order)
        require(np.array_equal(seeds, ORIGINS) and np.array_equal(used, lengths),
                'prefix recovery and padding independence')
    capacities = [int(np.minimum(sizes, 1 << b).sum()) for b in range(19)]
    require(capacities[m] == N and (m == 0 or capacities[m-1] < N), 'minimum budget')
    require(loss-1e-9 <= lengths.mean() <= q.mean() <= m, 'cost ordering')
    require(lengths.mean() < loss+1, 'prefix overhead')
    group = int(counts.argmax())
    first = offsets[group]
    examples = []
    for r in sorted({0, largest//2, largest-1}):
        seed = int(order[first+r])
        width = int(lengths[seed])
        val = int(words[seed]) >> int(short[seed])
        examples.append(dict(seed=seed, rank=r, code=format(val, f'0{width}b') if width else ''))
    return dict(mode=mode, family=MODES[mode], generation=t, distinct=len(sizes),
                largest_group=largest, fixed_bits=m, conditional_entropy=round(loss, 10),
                indexed_total_bits=int(q.sum()), prefix_total_bits=int(lengths.sum()),
                recoverable_by_budget=capacities, example_endpoint=group, examples=examples)


def main():
    matrices, census = read_sources()
    rows = []
    seen = set()
    for mode, step in enumerate(transitions()):
        end = ORIGINS.copy()
        for t in range(max(TIMES)+1):
            if t in TIMES:
                key = mode, t
                if key in matrices:
                    require(list(replay_counts(end)) == matrices[key]['matrix'], f'CA-022 {key}')
                    seen.add(key)
                rows.append(measure(mode, t, end, census[key]))
            if t < max(TIMES):
                end = step[end]
    require(len(census) == len(rows) == 30 and len(seen) == len(matrices) == 15, 'coverage')
    require(rows[1]['indexed_total_bits'] == 356352, 'CA-014 one-step reference')
    record = dict(
        id='AETHER-CA-026', recorded_at='2026-12-26', observation_status='VERIFIED',
        submitted_source=REPO + list(BLOBS)[1], source_links=[REPO+p for p in BLOBS],
        source_identifiers=BLOBS, related_records=['AETHER-CA-014','AETHER-CA-022',
                                                   'AETHER-CA-023','AETHER-CA-025'],
        retrieval_log=['Read CA-022, CA-023 and the CA-025 helpers at '+REV+'. Checked Git blob IDs.'],
        ancestry_status='Synthetic continuation within the same repository.', media_archived=False,
        states=N, checks=N*len(rows), check_unit='one origin at one family and generation, all recovery tests',
        fail=0, observed_content=dict(matrix_entries_matched=len(seen)*18*18,
                                     census_rows_matched=len(rows), results=rows),
        method=[
            'Enumerate every 18-bit seed. Group by endpoint, then rank seeds in ascending order.',
            'Fixed width equals ceil(log2(max group size)). An indexed label uses ceil(log2(group size)).',
            'For n seeds with q=ceil(log2(n)), use q-1 bits for ranks below 2^q-n and q bits for the rest, adding 2^q-n to long ranks. Singleton codes are empty.',
            'Verify decoding with both spare-bit values. At budget b, sum min(n,2^b) over groups. Array indices are budgets 0 through 18.'],
        claims=['The minimum fixed budget distinguishes every seed in the largest group and all smaller groups.',
                'Under a uniform seed prior, a balanced binary prefix tree minimizes mean single-seed prefix length within each known group.'],
        hypotheses=[], limitations=[
            'Costs are extra bits per seed given the exact endpoint, mode, time and shared rules. They exclude tables, decoding work, framing and storage of the endpoint.',
            'Labels identify originals at a selected generation. Earlier paths can be replayed deterministically. No online log or external provenance is asserted.',
            'Variation always toggles bit zero under the historical tie rule. Matching archival summaries does not establish a unique historical implementation.'])
    print(json.dumps(record, indent=2))


if __name__ == '__main__':
    main()
