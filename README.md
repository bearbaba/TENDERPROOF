# TENDERPROOF

**Transparent procurement as a GenLayer Intelligent Contract (v3.1).**

A price-only rule buys the cheapest non-compliant bid; a human committee can judge quality but opaquely. TenderProof splits the decision: validator LLMs judge only what needs judgement — how well a bid meets the published specification/rubric and what share of the specified work delivery evidence proves — while deterministic contract code does eligibility, deadlines, price scoring, weighting, ranking, escrow and refunds. The model never moves money and never picks the winner.

## Lifecycle

1. **OPEN** — `create_tender(tender_id, title, specification, rubric, quality_weight_bps, bidding_secs, score_secs, delivery_secs, grace_secs, inconclusive_winner_bp)` payable: `msg.value` funds the budget cap. Spec/rubric hashes and the quality/price weight are immutable from creation.
2. **BIDDING** — `submit_bid(tender_id, bid_id, price, proposal_url, summary, pinned_quote, evidence_sha256)`. One revisable bid per supplier, price within cap, buyer cannot bid, max 24 bids. The bid hash-locks its proposal page (pinned quote + sha256 of the whole normalized visible excerpt); duplicate URL/summary and near-duplicate summaries (≥85% token overlap) from other suppliers are rejected.
3. **SCORING** — after the bidding deadline anyone calls `score_bid(tender_id, bid_id)` per bid. Validators independently re-fetch the hash-locked page and re-run the judgement; decision fields are canonicalized to 10-point bands (compliance/quality floor, risk ceil — never crossing a threshold in the supplier's favour) and validators must agree **exactly** on the canonical values, so a ±15 raw wobble can never flip eligibility or the winner. Scoring after the score deadline is rejected. Fetch/pin/evidence/AI failure is inconclusive: attempt recorded, no punitive zero, nothing settles, retryable up to 3 attempts.
4. **AWARDED** — `finalize_award(tender_id)` once every bid is scored or attempts are exhausted (or the score window ends). Eligible bids: `quality_score = (3*quality + (100-risk))/4`, `price_score = 100*lowest_eligible_price/price`, `total_bps = quality_weight*quality_score + price_weight*price_score`. Highest total wins; ties break to lower price, then earlier bid. Unspent cap refunds to the buyer immediately. **The delivery deadline runs from the award moment**, so evaluation delay can never leave the winner already expired.
5. **DELIVERED** — winner submits hash-locked delivery evidence before the delivery deadline; `judge_delivery` releases the judged percentage (canonical 10-point band, exact validator agreement), the rest refunds. Inconclusive delivery settles nothing until the hard deadline (delivery + grace), and only if at least one judge attempt actually came back inconclusive — a never-judged delivery pays nothing — then the pre-committed `inconclusive_winner_bp` split applies in exact basis points. No delivery by deadline refunds the price in full.

Payouts are pull-based credits (`withdraw()`), restored if the transfer reverts.

## Safety properties

- Content-checked consensus, not range checks: a leader score validators cannot reproduce on the same canonical band is UNDETERMINED and moves nothing.
- Hash-locked evidence checked deterministically before any LLM call; a swapped page is `EVIDENCE_MISMATCH`, never scored on trust.
- Inconclusive ≠ zero: fetch/AI/schema failures never settle money punitively.
- Strict LLM schema (exact keys, integer scores); injected instructions in bid/evidence pages are untrusted data and cannot change the schema, thresholds or arithmetic.
- Missing/invalid block datetime reverts (fail closed) instead of returning 0.
- Accounting invariant asserted on every money write: `deposited == held + credits + withdrawn`, residual 0. No owner/admin/sweep.

## Worked example

Cap 10,000, quality weight 70%. Bid A: price 9,000, quality 90, risk 20 → total 8,070. Bid B: price 6,000, quality 70, risk 40 → total 7,690. A wins because the buyer declared quality worth 70% up front; anyone can recompute from stored state.

## Repository

- `contracts/TenderProof.py` — the Intelligent Contract (protocol `tenderproof-v3.1`).
- `tests/test_tenderproof.py` + `tests/stub_genlayer.py` — 130 contract tests incl. adversarial consensus, inconclusive paths and accounting.
- `docs/` — demo proposal/delivery pages used as hash-locked evidence.
- `artifacts/evidence-v31.json` — Studionet deploy + demo transaction evidence.

Testnet-oriented reference implementation; no real funds required or used.
