"""SELF-BOUND-035 executable toy admission model. Not production custody.

Run: python -m unittest self_bound_035.py -v
"""
from dataclasses import dataclass
from hashlib import sha256
import json
import unittest

def digest(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()

@dataclass(frozen=True)
class Accepted:
    identity: str
    state: int
    resource: int
    history: tuple
    used_nonces: frozenset

def propose(current: Accepted, delta: int, gain: int, cost: int, loss: int,
            nonce: str, authorized: bool, independent_evidence: bool,
            reserve_floor: int = 10):
    """Pure staged transition: (decision, accepted state); no disk/signature/network custody."""
    if not nonce or nonce in current.used_nonces or not authorized:
        return 'REJECT', current
    if not independent_evidence:
        return 'HOLD', current
    if not all(isinstance(x, int) and not isinstance(x, bool)
               for x in (delta, gain, cost, loss, reserve_floor)):
        return 'REJECT', current
    if gain < 0 or cost < 0 or loss < 0 or reserve_floor < 0:
        return 'REJECT', current
    next_resource = current.resource + gain - cost - loss
    if next_resource < reserve_floor:
        return 'REJECT', current
    next_state = current.state + delta
    receipt = digest({'identity': current.identity, 'before': current.state,
                      'after': next_state, 'resource': next_resource,
                      'nonce': nonce, 'previous': current.history[-1] if current.history else None})
    return 'ACCEPT', Accepted(current.identity, next_state, next_resource,
                              current.history + (receipt,),
                              current.used_nonces | {nonce})

class Qualification(unittest.TestCase):
    def setUp(self):
        self.a = Accepted('SELF', 4, 100, ('genesis',), frozenset())

    def call(self, **kw):
        p = dict(delta=2, gain=20, cost=10, loss=1,
                 nonce='challenge-1', authorized=True, independent_evidence=True)
        p.update(kw)
        return propose(self.a, **p)

    def test_accept_and_identity_history(self):
        decision, after = self.call()
        self.assertEqual(decision, 'ACCEPT')
        self.assertEqual((after.identity, after.state, after.resource), ('SELF', 6, 109))
        self.assertEqual(after.history[:len(self.a.history)], self.a.history)
        self.assertEqual(len(after.history), 2)

    def test_nonce_replay(self):
        _, after = self.call()
        decision, same = propose(after, 2, 20, 10, 1, 'challenge-1', True, True)
        self.assertEqual((decision, same), ('REJECT', after))

    def test_unauthorized(self):
        self.assertEqual(self.call(authorized=False), ('REJECT', self.a))

    def test_unknown_independent_evidence(self):
        self.assertEqual(self.call(independent_evidence=False), ('HOLD', self.a))

    def test_reserve_violation(self):
        self.assertEqual(self.call(cost=120), ('REJECT', self.a))

    def test_negative_or_noninteger_flows(self):
        for overrides in ({'gain': -1}, {'cost': 3.1}, {'loss': True}):
            self.assertEqual(self.call(**overrides), ('REJECT', self.a))

    def test_deterministic_receipt(self):
        self.assertEqual(self.call(), self.call())

    def test_input_state_immutable(self):
        self.call()
        self.assertEqual(self.a, Accepted('SELF', 4, 100, ('genesis',), frozenset()))

if __name__ == '__main__':
    unittest.main()
