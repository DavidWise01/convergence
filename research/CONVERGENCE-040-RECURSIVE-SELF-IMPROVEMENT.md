# CONVERGENCE-040 — Brace / Box / Toroid Bounded Self-Improvement

## User-established grammar

The architecture has three nested tiers, each with three sections, and a strict trust boundary between self-generated proposals and external observations.

**Brace A — i (self)**
1. Define self: record immutable current baseline and capabilities.
2. Refine self: submit an exact candidate digest and evidence.
3. Fine self: evaluate a candidate with explicit gates, rather than granting permission to modify live code.

**Box A — id (time and memory)**
1. Define time relative to self.
2. Require all nine time coordinates: year, month, day; hour, minute, second; degree, arcminute, arcsecond.
3. Memory cycle: past reads, present lives, future writes. These are distinct roles, not fabricated historical lives.

**Toroid A — sid (self and others)**
1. Self-to-others: produce a falsifiable proposal rather than assuming its validity.
2. Receive, mirror, reflect: receive external evidence, mirror a counterfactual, reflect discrepancies.
3. Others != self: require distinct external origin labels and source digests. Distinct metadata alone does not prove institutionally independent evidence.

## Bounded proposal protocol

The deterministic Python 040 controller is **observation-only**. It has finite epoch, proposal, observation and payload limits. Each proposal binds its parent baseline digest, exact candidate digest, two or more source-distinct observed records, the 9-coordinate time map, the 3-phase memory cycle and receive/mirror/reflect account. It is not accepted until all three explicit gates allow it: define_self, fine_self, others_not_self.

Accepting a proposal creates an exact SHA-256-bound **plan receipt** with execution=NOT_EXECUTED. It never rewrites its source, changes its baseline digest, executes arbitrary code, invokes an AI model, deploys a self-update, or grants itself authority.

Important caveat: distinct origin labels and source digests are syntactic checks, not strong cryptographic independent custody, just as CONVERGENCE-037–039 keep external independence on HOLD. Full verification of any actual software improvement would require explicit authorized test execution and independently reviewed evidence.

## Test qualification

24 synthetic deterministic tests cover tier anatomy, nine time coordinates, three memory and mirror phases, non-execution, stale baseline, self-impersonating other, duplicate origin, duplicate digest, malformed temporal map, invalid temporal values, missing memory/reflection phase, gate veto, consumed proposal, finite epochs, observation/proposal ceilings, payload ceiling, duplicate proposal, competing successor, false highwater, invalid capacity, missing observations and receipt digest.

Run: PYTHONPATH=research/recursive040 python -m unittest discover -s research/recursive040 -p 'test_*.py' -v

## Next natural bound

CONVERGENCE-041 — controlled proposal evaluation. Bind each candidate to a reproducible test result, immutable executable digest, human approval, and rollback before any real deployment. Preserve both an observation-only safe baseline and external scientific HJC-125 reconstruction HOLD.
