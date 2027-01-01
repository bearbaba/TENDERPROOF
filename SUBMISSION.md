# TENDERPROOF — Portal submission draft (Intelligent Contracts)

One-liner: Transparent procurement where validator LLMs score hash-locked bids against a published spec/rubric and deterministic code ranks, escrows and refunds.

Description: Buyer funds a budget cap and publishes an immutable specification, rubric and quality/price weight. Suppliers submit one hash-locked proposal each (pinned quote + sha256 of the judged excerpt). Validators independently re-fetch and re-score compliance/quality/risk, agreeing exactly on the canonical decision field (eligibility + quality-score band), so validator score wobble cannot flip the winner; fetch/AI failures are inconclusive and retryable, never punitive zeros. Deterministic code computes price scores, totals, winner, refunds and delivery release; the delivery clock starts at award. Accounting invariant deposited = held + credits + withdrawn is asserted on every money write.

Evidence: GitHub repo, 130 contract tests, Studionet contract + demo transactions in artifacts/evidence-v31.json.
Contract: https://explorer-studio.genlayer.com/address/0xcb51344953D599eaA12fBa36ca28447078BBA029
