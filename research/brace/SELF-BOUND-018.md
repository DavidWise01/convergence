# SELF-BOUND-018 — The Cooperative Economy: Baseline, Contribution and Public Value Return

Series: SELF 019 — The Cooperative Economy
Date: 2026-12-13
Status: DESIGN SPECIFICATION ONLY; statutory authority, budgets, execution tests and independent finality NOT ESTABLISHED.

## Core economic proposal

For eligible participant i:
A_i = B_i + sum_k(w_k * verified(c_(i,k))) + P_i

B_i is an authorized baseline benefit, c_(i,k) is an eligible verified contribution, w_k is a published category weighting or compensation rate, and P_i is an authorized allocation from actual public-value surplus. These are policy variables, not currently established entitlements or measured returns.

An identifier or UUID is not proof of personhood, residency, age, entitlement, work or monetary value and must not automatically permit data collection or tracking. Deduplication requires privacy-preserving lawful enrollment, due process and an appeal path. Do not equate contribution with raw logging, engagement, or data extraction.

## Public value and utilities

The public-value domain may examine utilities and infrastructure funded by taxation or publicly controlled assets: water, energy, broadband, transportation, housing, healthcare and other defined services. Public financing is not equivalent to legal public ownership; public asset governance must identify title, debts, subsidy restrictions, private rights, operating costs and beneficiaries.

One may propose subsidized access, community ownership, or profit/savings sharing, but only legally distributable surplus may be counted in P_i. A public service at deficit cannot be assumed to yield a dividend. Savings without cash realization are not immediately distributable funds.

## Fiscal constraint

For total authorized participants N and time window t:
sum_i A_i(t) + Operating(t) + RequiredReserves(t) + DebtService(t) <= LegallyAvailableFunding(t)

Any policy must identify appropriations, permissible revenue sources, constraints on dedicated funds, state/federal benefit interactions, and who has authority to collect and distribute payments. State action does not supersede federal statutes, taxes, eligibility rules or constitutional rights.

## Contribution categories

Potential contribution units may include caregiving, education, paid and unpaid labor, environmental stewardship, creative work, health support, research, infrastructure maintenance and public service. Use transparent criteria, auditable methods, reasonable accommodations and appeal rights. Value can exist without digital visibility, public internet access or measurable engagement.

Contribution verification must be proportional, consent-based where required and privacy-preserving. Log minimal necessary data, define retention periods and forbid mandatory sale of personal metrics. A participant may decline optional data monetization without forfeiting a basic benefit if the enacted program promises unconditional eligibility.

## Allocation governance

1. ISSUE policy version, budget, authority scope, eligibility and evaluation criteria.
2. VERIFY identity claims only through proportionate lawful evidence; reject forged or duplicate claims without erasing prior records.
3. VALIDATE verified contribution receipts against eligibility and anti-double-counting checks.
4. CALCULATE funded baseline and merit allocations, plus available public-return pool after obligations.
5. REVIEW equity, disability access, household incentives and protected-category disparate impact.
6. AUTHORIZE and atomically disburse under the correct public authority. Use idempotent payment references to block duplicate transfers.
7. RETAIN a privacy-protective audit trail, dispute mechanism and provenance of changing policy rates.
8. HOLD if funds, legal power, beneficiary status, provenance or correct amounts cannot be established.

## Refusal and collective governance

Keep identity independent from state and federation membership. A collective quorum can decide shared resource policy within its charter, but cannot unilaterally extract personal data, rewrite member history, override protected consent or mint funds. Explicit right to refuse optional contributions and data programs survives delegation.

## Required tests (NOT EXECUTED)

- Budget conservation: expenditures and reserves do not exceed lawful available resources.
- Duplicate identities, duplicate contribution receipts and double disbursement denied.
- Unfunded dividend and restricted-source revenue cannot be allocated.
- Disability, caregiving and non-digital work do not disappear from eligibility calculations.
- Proposed surveillance-driven merit rejected where consent or legal basis is absent.
- Source/provenance substitution, stale budget version and forged public asset return fail closed.
- Crash and retry do not generate duplicate payments or lose qualified ledger evidence.
- Refusal of optional data use does not silently mutate baseline eligibility.
- Conflicting fiscal and authority evidence produce HOLD, not fabricated surpluses.

## Next
SELF 020 — The Civilizational Self: resource conservation, intergenerational capital, shared institutions, ecological limits and plural jurisdiction.

IDENTITY: UNCHANGED
HISTORY: APPEND ONLY
IMPLEMENTATION: HOLD
EXTERNAL FINALITY: HOLD
