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
