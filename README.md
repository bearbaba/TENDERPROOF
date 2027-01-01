# TENDERPROOF

**Transparent procurement as a GenLayer Intelligent Contract (v3.3).**

A price-only rule buys the cheapest non-compliant bid; a human committee can judge quality but opaquely. TenderProof splits the decision: validator LLMs judge only what needs judgement — how well a bid meets the published specification/rubric and what share of the specified work delivery evidence proves — while deterministic contract code does eligibility, deadlines, price scoring, weighting, ranking, escrow and refunds. The model never moves money and never picks the winner.

## Lifecycle

1. **OPEN** — `create_tender(tender_id, title, specification, rubric, quality_weight_bps, bidding_secs, score_secs, delivery_secs, grace_secs, inconclusive_winner_bp)` payable: `msg.value` funds the budget cap. Spec/rubric hashes and the quality/price weight are immutable from creation.
2. **BIDDING** — `submit_bid(tender_id, bid_id, price, proposal_url, summary, pinned_quote, evidence_sha256)`. One revisable bid per supplier, price within cap, buyer cannot bid, max 24 bids. The bid hash-locks its proposal page (pinned quote + sha256 of the whole normalized visible excerpt); duplicate URL/summary and near-duplicate summaries (≥85% token overlap) from other suppliers are rejected.
3. **SCORING** — after the bidding deadline anyone calls `score_bid(tender_id, bid_id)` per bid. Validators independently re-fetch the hash-locked page and re-run the judgement; validators must agree **exactly** on the decision field — eligibility plus the composite quality-score canonicalized to a 20-point band — so a ±15 raw wobble inside a band can never flip the winner and wobble across bands aborts instead of settling. Scoring after the score deadline is rejected. Fetch/pin/evidence/AI failure is inconclusive: attempt recorded, no punitive zero, nothing settles, retryable up to 3 attempts.
4. **AWARDED** — `finalize_award(tender_id)` once every bid is scored or attempts are exhausted (or the score window ends). Eligible bids: composite `quality_score = (3*quality + (100-risk))//4` is canonicalized down to a 20-point `quality_score_band` (the exact consensus decision field, with eligibility); `price_score = 100*lowest_eligible_price//price`; `total_bps = (quality_weight_bps*quality_score_band + (10000-quality_weight_bps)*price_score)//100`. Ranking uses only the canonical band, never raw scores. Highest total wins; ties break to lower price, then earlier bid. Unspent cap refunds to the buyer immediately. **The delivery deadline runs from the award moment**, so evaluation delay can never leave the winner already expired.
5. **DELIVERED** — winner submits hash-locked delivery evidence before the delivery deadline; `judge_delivery` releases the judged percentage (canonical 20-point band, exact validator agreement), the rest refunds. Inconclusive delivery settles nothing until the hard deadline (delivery + grace). `settle_inconclusive_delivery` applies the pre-committed `inconclusive_winner_bp` split in exact basis points only when at least one judge attempt came back FETCH_ERROR/AI_ERROR **and** the delivery has no mismatch history. Mismatch is sticky: `judge_history` records every inconclusive outcome and `mismatch_seen` is set permanently by PIN_MISMATCH/EVIDENCE_MISMATCH — a later FETCH/AI failure never erases it, so error ordering can never turn a mismatch into a paid split. A mismatch (or never-judged) delivery past the hard deadline ends via `expire_unjudged_delivery`: full winning price refunded to the buyer exactly once, winner paid nothing. If the evidence page is restored, a retry that reaches JUDGED settles normally. No delivery by deadline refunds the price in full.

Payouts are pull-based credits (`withdraw()`), restored if the transfer reverts.

## Safety properties

- Content-checked consensus, not range checks: a leader score validators cannot reproduce on the same canonical band is UNDETERMINED and moves nothing.
- Hash-locked evidence checked deterministically before any LLM call; a swapped page is `EVIDENCE_MISMATCH`, never scored on trust.
- Inconclusive ≠ zero: fetch/AI/schema failures never settle money punitively.
- Strict LLM schema (exact keys, integer scores); injected instructions in bid/evidence pages are untrusted data and cannot change the schema, thresholds or arithmetic.
- Missing/invalid block datetime reverts (fail closed) instead of returning 0.
- Sticky mismatch history: PIN/EVIDENCE mismatch can never be overwritten by a later fetch/AI error; settle checks the full `judge_history`, expire refunds the buyer.
- Known limits, stated plainly: the 20-point canonical band is coarse (a 99 and an 80 composite can share a band, letting price/tie-break decide); hash-lock covers the first 4,000 normalized visible characters of the evidence excerpt; the inconclusive split for pure fetch/AI failure is a buyer-committed policy choice at tender creation (`inconclusive_winner_bp`, settable to 0), not a judgement that work was delivered.
- Accounting invariant asserted on every money write: `deposited == held + credits + withdrawn`, residual 0. No owner/admin/sweep.

## Worked example

Cap 10,000, quality weight 70%. Bid A: price 9,000, quality-score band 80 → total 7,580. Bid B: price 6,000, quality-score band 60 → total 7,200. A wins because the buyer declared quality worth 70% up front; anyone can recompute from stored state.

## Repository

- `contracts/TenderProof.py` — the Intelligent Contract (protocol `tenderproof-v3.3`).
- `tests/test_tenderproof.py` + `tests/stub_genlayer.py` — 150 contract tests incl. adversarial consensus, inconclusive paths and accounting.
- `docs/` — demo proposal/delivery pages used as hash-locked evidence.
- `artifacts/evidence-v33.json` — Studionet deploy + demo transaction evidence.
- `artifacts/evidence-v33-rpc.json` — independent RPC re-check: chain id, contract balance after withdraw, `get_stats`, finalized receipts.
- `artifacts/test-log-v33.txt` — 150-test run log for the frozen v3.3 code.

Testnet-oriented reference implementation; no real funds required or used.
