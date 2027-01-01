# TENDERPROOF security notes

## Trust model
- Buyer trusts: validator consensus on compliance/quality/risk and delivered percentage, within stated tolerances. Everything else (eligibility, ranking, escrow, refunds, deadlines) is deterministic contract code.
- Suppliers trust: spec/rubric/weights immutable after creation; their hash-locked proposal is what gets judged; inconclusive fetch/AI failures never score them zero.
- Nobody trusts the deployer: no owner, admin key, pause or sweep.

## P0 fixes in v2 (vs v1)
1. **Validator content check** — v1 validators only range-checked leader scores. v2 validators re-fetch + re-judge independently and must agree within ±15 per score and on the same side of compliance/risk thresholds (delivery: ±15 and 0%/100% boundaries). Disagreement = UNDETERMINED, no state/money change.
2. **Delivery deadline** — v1 counted delivery from tender creation, so late evaluation could expire the winner instantly. v2 starts the delivery clock at award.
3. **Fetch error ≠ settle** — v1 scored unfetchable proposals 0 and settled delivery at 0%. v2 records inconclusive attempts, retries, and only applies the pre-committed inconclusive split after the hard deadline.
4. **Hash-locked proposals** — pinned quote + sha256 of the full normalized excerpt, verified before any LLM call; page swaps are `EVIDENCE_MISMATCH`.
5. **`_now` fail-closed** — missing/invalid block datetime reverts instead of returning 0.
6. **Reasonable winner deadline** — bounded bidding/score/delivery/grace windows; finalize is permissionless after the score window so a buyer cannot strand bids.

## Residual risks (stated plainly)
- LLM variance beyond tolerance causes UNDETERMINED retries; bounded attempts + score window keep liveness, at the cost of excluding persistently inconclusive bids.
- Hash lock covers the first 4,000 visible characters; content beyond the excerpt bound is not judged.
- Sybil suppliers with genuinely different proposals are bounded by the 24-bid cap and duplicate checks, not eliminated.
- A supplier whose page stays down through the score window is excluded rather than scored — availability is part of bidding.
- Testnet demo only; not audited for mainnet value.

## P0 fixes in v3.1 (ChatGPT adversarial review)
1. **Decision-field consensus** — ±15 tolerance could flip the winner. Consensus is exact on the decision field (eligibility + composite quality-score 20-point band; delivery percent 20-point band); ranking and payout use canonical band values only. (Band-5/10 exact agreement on three raw fields proved too strict live on Studionet — leader rotations, no settlement — hence the single composite decision field.)
2. **Unjudged inconclusive settle** — a delivery nobody judged could collect the inconclusive split, and bps were truncated to percent. Settle now requires >=1 judge attempt that returned inconclusive, and pays exact `price * bp / 10000`.
3. **Score after deadline** — `score_bid` now rejects calls after `score_deadline`.
Regression tests: `tests/test_v31_regressions.py` (failed before, pass after; 130 total).

## P0 fixes in v3.3

- `expire_unjudged_delivery` after hard deadline refunds buyer exactly once (never-judged or PIN/EVIDENCE mismatch).
- PIN/EVIDENCE mismatch can never settle for the winner; only FETCH/AI inconclusive keeps the pre-committed split.
- 12 regressions (142 tests): expire timing/once, mismatch settle rejection, fetch/AI split, no buyer race, mismatch retry after page restored.

## v3.3 sticky mismatch history

PIN/EVIDENCE mismatch is recorded in `mismatch_seen`/`judge_history` and is never erased by a later FETCH_ERROR (incl. HTTP 504) or AI_ERROR. `settle_inconclusive_delivery` checks the full history; `expire_unjudged_delivery` ends a mismatch-history delivery refunding the buyer. A conclusive JUDGED retry after the page is restored still settles.
