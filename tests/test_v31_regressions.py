"""v3.1 regressions: 3 ChatGPT P0s (decision-field consensus,
unjudged inconclusive settle + bps truncation, score after deadline)."""
import pytest
import stub_genlayer as stub
from test_tenderproof import (Harness, scores, gl, tp, BUYER, ALICE, BOB,
                              DAVE, GEN, T0, PAGE_A, PAGE_B, DELIVERY,
                              PIN_D, HASH_D, SUM_B, PIN_B, HASH_B)


@pytest.fixture()
def h():
    return Harness()


def submit_delivery(h):
    t = h.tender()
    h.as_user(ALICE, now=t["awarded_at"] + 10)
    return h.c.submit_delivery("t1", "https://example.com/delivery",
                               "installed", PIN_D, HASH_D)


def judge(h, llm, page=DELIVERY, now=None):
    t = h.tender()
    stub.queue_judgement(gl, page, llm)
    h.as_user(DAVE, now=now or (t["awarded_at"] + 20))
    return h.c.judge_delivery("t1")


# P0-1: +/-15 validator spread must not change the winner: decision
# fields are canonicalized to decision bands and consensus is exact
# on the canonical value.
@pytest.mark.parametrize("leader,validator", [
    (scores(90, 90, 20), scores(90, 75, 20)),   # quality -15
    (scores(90, 90, 20), scores(90, 90, 60)),   # risk band differs
    (scores(90, 90, 20), scores(55, 90, 20)),   # eligibility differs
    (scores(90, 90, 20), scores(90, 70, 20)),   # quality band differs
])
def test_score_band_disagreement_aborts(h, leader, validator):
    h.create(); h.bid()
    with pytest.raises(tp.gl.vm.UserError):
        h.score("ba", (leader, validator))
    assert h.get_bid("ba")["score_status"] == "UNSCORED"


def test_score_same_band_agrees_and_canonicalizes(h):
    h.create(); h.bid()
    assert h.score("ba", (scores(91, 94, 21),
                          scores(94, 91, 24))) == "SCORED"
    b = h.get_bid("ba")
    assert (b["compliance"], b["quality"], b["risk"]) == (90, 90, 30)


@pytest.mark.parametrize("raw,canon,eligible", [
    (scores(64, 90, 20), (60, 90, 20), True),
    (scores(59, 90, 20), (50, 90, 20), False),
    (scores(90, 90, 79), (90, 90, 80), True),
    (scores(90, 90, 81), (90, 90, 90), False),
])
def test_canonical_thresholds_never_cross(h, raw, canon, eligible):
    h.create(); h.bid()
    h.score("ba", raw)
    b = h.get_bid("ba")
    assert (b["compliance"], b["quality"], b["risk"]) == canon
    assert b["eligible"] is eligible


def test_winner_uses_canonical_not_raw_scores(h):
    # Raw totals would crown Alice (q94); canonical q90 for both makes
    # Bob's lower price decisive. A +/-15 wobble cannot flip this.
    h.create(qw=9000)
    h.bid(price=9 * GEN)
    h.bid(BOB, "bb", 89 * GEN // 10, summary=SUM_B, pin=PIN_B,
          ev_hash=HASH_B, now=T0 + 20)
    h.score("ba", scores(90, 94, 20), PAGE_A)
    h.score("bb", scores(90, 90, 20), PAGE_B)
    h.as_user(DAVE, now=T0 + 3601)
    h.c.finalize_award("t1")
    assert h.tender()["winner"] == BOB


@pytest.mark.parametrize("leader,validator", [(80, 65), (80, 74),
                                              (50, 35)])
def test_delivery_band_disagreement_aborts(h, leader, validator):
    h.awarded(); submit_delivery(h)
    with pytest.raises(tp.gl.vm.UserError):
        judge(h, ({"delivered_percent": leader, "reason": "x"},
                  {"delivered_percent": validator, "reason": "y"}))
    assert h.tender()["status"] == "AWARDED"
    assert h.credit(ALICE) == 0


def test_delivery_same_band_pays_canonical(h):
    h.awarded(); submit_delivery(h)
    assert judge(h, ({"delivered_percent": 84, "reason": "x"},
                     {"delivered_percent": 81, "reason": "y"})) == "JUDGED"
    assert h.credit(ALICE) == 9 * GEN * 80 // 100


# P0-3: scoring after the score deadline is forbidden.
def test_score_after_score_deadline_rejected(h):
    h.create(); h.bid()
    with pytest.raises(tp.gl.vm.UserError):
        h.score("ba", scores(), PAGE_A, now=T0 + 7201)
    assert h.get_bid("ba")["score_status"] == "UNSCORED"


def test_score_at_score_deadline_ok(h):
    h.create(); h.bid()
    assert h.score("ba", scores(), PAGE_A, now=T0 + 7200) == "SCORED"


# P0-2: inconclusive settle requires a judged-inconclusive attempt
# and pays exact basis points, not truncated percent.
def test_settle_inconclusive_unjudged_rejected(h):
    h.awarded(); submit_delivery(h)
    t = h.tender()
    h.as_user(DAVE, now=t["delivery_deadline"] + 3601)
    with pytest.raises(tp.gl.vm.UserError):
        h.c.settle_inconclusive_delivery("t1")
    assert h.credit(ALICE) == 0
    assert h.tender()["status"] == "AWARDED"


@pytest.mark.parametrize("inc_bp", [1, 3333, 5000, 9999])
def test_settle_inconclusive_exact_bps(h, inc_bp):
    h.create(inc_bp=inc_bp)
    h.bid()
    h.bid(BOB, "bb", 6 * GEN, summary=SUM_B, pin=PIN_B,
          ev_hash=HASH_B, now=T0 + 20)
    h.score("ba", scores(90, 90, 20), PAGE_A)
    h.score("bb", scores(80, 70, 40), PAGE_B)
    h.as_user(DAVE, now=T0 + 3601)
    assert h.c.finalize_award("t1") == "AWARDED"
    submit_delivery(h)
    assert judge(h, None, page=Exception("down")) == "FETCH_ERROR"
    t = h.tender()
    h.as_user(DAVE, now=t["delivery_deadline"] + 3601)
    h.c.settle_inconclusive_delivery("t1")
    paid = 9 * GEN * inc_bp // 10000
    assert h.credit(ALICE) == paid
    assert h.credit(BUYER) == GEN + (9 * GEN - paid)
    h.assert_conserved()
