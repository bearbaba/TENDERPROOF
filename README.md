# TENDERPROOF

**Transparent procurement as a GenLayer Intelligent Contract.**

A price-only rule buys the cheapest non-compliant bid. A human committee can judge quality, but opaquely and slowly. TenderProof splits the decision the way GenLayer makes possible:

- **The LLM, under validator consensus, judges only what needs judgement** — how well each bid meets the published specification and rubric, and whether the delivered work matches what was awarded.
- **Deterministic contract code does everything that must be exact** — eligibility, deadlines, price scoring, weighting, ranking, escrow, refunds.

The model never moves money and never picks the winner. It returns bounded scores (compliance / quality / risk, each 0–100) that the contract validates, clamps and combines with prices it already holds.

## Lifecycle

1. **OPEN** — `create_tender(title, specification, rubric, quality_weight_bps, bidding_seconds, delivery_seconds)` payable: `msg.value` funds the budget cap in escrow. The quality/price weight (10%–90% quality) is fixed before any bid exists, so it cannot be tuned to favour a bidder.
2. **BIDDING** — `submit_bid(tender_id, price, proposal_url, summary)`. One bid per supplier, revisable while open; price must be within the funded cap; the buyer cannot bid. Max 24 bids so evaluation stays bounded.
3. **AWARDED** — after the deadline anyone calls `evaluate(tender_id)`. Each proposal page is fetched and scored against spec + rubric. Eligibility is a contract rule, not a model opinion: compliance ≥ 60 and risk ≤ 80. For eligible bids:

   ```
   quality_score = (3*quality + (100 - risk)) / 4
   price_score   = 100 * lowest_eligible_price / bid_price
   total_bps     = quality_weight*quality_score + price_weight*price_score
   ```

   Highest total wins; ties break to the lower price, then the earlier bid. The unspent part of the cap is refunded to the buyer immediately; the winning price stays in escrow. Every score and rationale is stored onchain (`get_bid`), and the award rationale is stored on the tender (`get_tender`) — the audit trail is the contract state itself.
4. **DELIVERED** — `submit_delivery(tender_id, evidence_url, note)` (winner only). Consensus judgement estimates the delivered percentage against the specification, strictly: undocumented claims count as not delivered. That fraction of the price is released; the rest returns to the buyer.
5. **CANCELLED** — no bids, no eligible bid, buyer cancel before award, or buyer reclaim after the delivery deadline. Full refunds in every path.

Payouts are pull-based: `withdraw()` pays out accumulated credits, so a failing recipient cannot block anyone else.

## Why this needs an Intelligent Contract

"Does this proposal actually meet the specification?" and "was the specified work delivered?" are natural-language judgements over web evidence. No deterministic contract can answer them, and a single offchain evaluator reintroduces exactly the capture risk procurement rules exist to prevent. GenLayer validators reach consensus on the judgement; the contract keeps the arithmetic and the money deterministic.

## Safety properties

- Scores outside 0–100 or malformed model output can never win money: validators reject out-of-range results and the contract clamps everything before use.
- A bid above the funded cap is rejected at submission, so escrow always covers the award.
- Proposal and evidence pages are untrusted data: prompts instruct the model to ignore instructions embedded in them, and only a fixed JSON schema is accepted back.
- Deadlines, weights and eligibility thresholds are set before evaluation and cannot be changed afterwards.

## Worked example

Cap 10,000, quality weight 70%. Bid A: price 9,000, quality 90, risk 20 → quality_score 87, price_score 66 (lowest 6,000) → total 8,070. Bid B: price 6,000, quality 70, risk 40 → quality_score 67, price_score 100 → total 7,690. A wins despite costing 50% more, because the buyer declared quality worth 70% up front — and anyone can recompute that from stored state.

## Repository

- `contracts/TenderProof.py` — the Intelligent Contract (GenLayer Python, runner v0.2.16).
- `tests/test_scoring.py` — deterministic scoring/eligibility tests mirroring the contract arithmetic.

## Status

Testnet-oriented reference implementation. Deploy with GenLayer Studio or the GenLayer CLI against studionet; no real funds are required or used.
