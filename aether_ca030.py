"""AETHER-CA-030. Run python aether_ca030.py in a convergence checkout with NumPy.
Prints the deterministic evidence record. No network calls or writes.
"""
from pathlib import Path
from math import gcd, lcm
import hashlib
import json
import numpy as np
from aether_ca027 import MODES, N, ORIGINS, graph, jump, jump_table, require, transitions

REV = '970da3d48ff8c37ccbda06d905636def1460641e'
BASE = 'https://github.com/DavidWise01/convergence/blob/' + REV + '/'
INPUT = 'evidence/candidates/2026-12-27-aether-ca-029.json'
PINS = {INPUT: '864333d3b4de22695b51566213167d3f46b69cf5',
        'aether_ca027.py': '9ee73122d0ca72d79884c3ab16b7b83eb8a87f7c',
        'aether_ca026.py': '5e0278568f479ff481ab939f9a2281752782a335',
        'aether_ca025.py': 'a6ee489f81603028d7d28ee75a5bb56d493675d2'}
RING = '{[(<>)]}'
DEPTHS = [1, 2, 3, 4, 3, 2, 1, 0]
SAMPLES = [0, 1, 169, 511, 8192, N-1]


def archive():
    for path, sha in PINS.items():
        raw = (Path(__file__).parent / path).read_bytes()
        require(hashlib.sha1(f'blob {len(raw)}\0'.encode()+raw).hexdigest() == sha, path)
        if path == INPUT:
            data = json.loads(raw)
    rows = data['observed_content']['results']
    require(data['id'] == 'AETHER-CA-029' and [r['family'] for r in rows] == MODES,
            'archive order')
    return rows


def paired(step):
    # The fourth image coarsens all earlier groups. A seed's rank in its
    # fourth-image group therefore distinguishes it at each inward depth.
    path = [ORIGINS]
    for _ in range(4):
        path.append(step[path[-1]])
    center = path[4]
    sizes = np.bincount(center, minlength=N)
    peak = int(sizes.max())
    bits = (peak-1).bit_length()
    offsets = sizes.cumsum()-sizes
    order = np.argsort(center, kind='stable')
    rank = np.empty(N, np.int32)
    rank[order] = ORIGINS-offsets[center[order]]
    require(int(rank.max()) == peak-1 and peak <= 1 << bits, 'payload range')
    require(bits == 0 or peak > 1 << (bits-1), 'width lower bound')

    # Static decoder for a closing edge. Its inputs are the current depth,
    # current state, and group rank. It never reads a saved per-seed path.
    def restore(current, depth, label):
        central = current
        for _ in range(4-depth):
            central = step[central]
        require(np.all((label >= 0) & (label < sizes[central])), 'rank outside group')
        origin = order[offsets[central]+label].astype(np.int32)
        recovered = origin
        for _ in range(depth-1):
            recovered = step[recovered]
        require(np.array_equal(step[recovered], current), 'incompatible rank')
        return recovered

    current = ORIGINS.copy()
    depth = 0
    phase = 0
    distinct = []
    sample_path = []
    pairs = dict(zip('{[(<', '}])>'))
    stack = []
    for target in DEPTHS:
        symbol = RING[phase]
        if symbol in pairs:
            stack.append(pairs[symbol])
            current = step[current]
            depth += 1
        else:
            require(stack and stack.pop() == symbol, 'unmatched closer')
            current = restore(current, depth, rank)
            depth -= 1
        require(depth == target and np.array_equal(current, path[depth]), 'phase mismatch')
        distinct.append(int(np.count_nonzero(np.bincount(current, minlength=N))))
        sample_path.append(current[SAMPLES].tolist())
        phase = (phase+1) % len(RING)
    require(phase == depth == 0 and np.array_equal(current, ORIGINS), 'closure')
    require(not stack, 'unclosed pair')
    return dict(center_peak=peak, rank_bits=bits, distinct_after_phase=distinct,
                closed=N, samples=[dict(seed=s, rank=int(rank[s]), states=list(trace))
                                   for s,trace in zip(SAMPLES,zip(*sample_path))])


def forward(step, old):
    depth, cycles = graph(step)
    period = lcm(*set(map(len, cycles)))
    require(depth == old['last_merge'] and period == old['period'], 'CA-029 mismatch')
    full_turn = lcm(8, period)
    laps = full_turn//8
    powers = jump_table(step, max(8, depth+full_turn))
    end = jump(powers, 8)
    returns = int(np.count_nonzero(end == ORIGINS))
    require(returns == sum(len(c) for c in cycles if 8 % len(c) == 0), 'eight-step control')
    late = jump(powers, depth)
    require(np.array_equal(late, jump(powers, depth+full_turn)), 'joint return')
    require(laps == period//gcd(8,period), 'minimum lap modulus')
    # Aggregate phase classes for an eight-position clock on the original map.
    hist = np.bincount(late, minlength=N)
    groups = [int(hist[c].reshape(-1, gcd(8,len(c))).sum(0).max()) for c in cycles]
    maximum = max(groups)
    require(maximum == dict(old['peak_by_period_divisor'])[gcd(8,period)], 'phase classes')
    witness = None
    if depth:
        # Same actual endpoint, same clock reading. At zero only y is possible.
        # At a late complete turn x can also lead to y.
        later = max(1, (depth+full_turn-1)//full_turn)*full_turn
        require(later == full_turn, 'test horizon')
        after = jump(powers,later)
        mass = np.bincount(after, minlength=N)
        y = int(mass.argmax())
        x = int(np.flatnonzero((after == y) & (ORIGINS != y))[0])
        require(after[y] == y and mass[y] > 1 and later % 8 == 0, 'collision witness')
        witness = dict(endpoint=y, extra_seed=x, second_time=later,
                       candidates_at_zero=1, candidates_at_return=int(mass[y]))
    return dict(after_eight_returns=returns, phase_peak=maximum,
                phase_label_bits=(maximum-1).bit_length(), last_merge=depth,
                trajectory_period=period, lap_modulus=laps, joint_period=full_turn,
                early_ambiguity=witness)


def main():
    source = archive()
    rows = [dict(family=old['family'], paired=paired(step), forward=forward(step,old))
            for old,step in zip(source,transitions())]
    record = dict(id='AETHER-CA-030', recorded_at='2026-12-27', observation_status='VERIFIED',
        submitted_source=BASE+INPUT, source_identifiers=PINS, source_links=[BASE+k for k in PINS],
        related_records=['AETHER-CA-029'], ancestry_status='Synthetic continuation in convergence.',
        retrieval_log=['Rechecked pinned inputs at '+REV+'. Verified Git blob IDs.'],
        media_archived=False, states=N, checks=N*len(rows)*8, fail=0,
        check_unit='one seed, rule and paired phase checked against its target state',
        observed_content=dict(ring=RING, depth_after_symbol=DEPTHS, closed_orbits=N*len(rows), results=rows),
        method=['Advance the phase modulo eight. The opening half applies the rule four times. Matching closers restore one level per phase.',
                'Keep a fixed ascending seed rank within each fourth-image group. Recompute the center from the current state and use its group lookup and rank to reverse each edge.',
                'As a control, run the original rule forward eight times. Verify its cycle census and eight-phase ambiguity against CA-029.',
                'With uninterrupted forward evolution the minimum lap modulus for exact post-merge sets with the eight-symbol display is P/gcd(P,8), where P is the LCM of cycle lengths.'],
        claims=['Each paired traversal closes on its seed and its starting phase.',
                'For the same visible forward states, the largest fourth-image group sets the minimum fixed supplementary rank width.',
                'In the uninterrupted forward control, the glyph can repeat without the state repeating.'],
        hypotheses=[], limitations=['The paired rule deliberately retraces four edges. It changes the original forward-only dynamics.',
            'Widths exclude the known phase, rule and shared table. Recovery assumes valid labels.',
            'The additional lap counter is for the forward control only. Purely cyclic time cannot distinguish every transient generation in merging families.'])
    print(json.dumps(record, indent=2))


if __name__ == '__main__':
    main()
