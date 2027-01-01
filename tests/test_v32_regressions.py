"""v3.2: expire unjudged/mismatch delivery refunds buyer once;
PIN/EVIDENCE mismatch never settles for winner; FETCH/AI retryable
inconclusive keeps pre-committed split."""
import pytest
import stub_genlayer as stub
from test_tenderproof import (Harness, gl, tp, BUYER, ALICE, DAVE, GEN,
                              PAGE_B, DELIVERY, PIN_D, HASH_D)

PIN_PAGE = b"<html><body>Nothing relevant here at all.</body></html>"
EVID_PAGE = (b"<html><body>Forty tablets installed, training "
             b"completed, but only ten units.</body></html>")


@pytest.fixture()
def h():
    return Harness()


def submit(h):
    t = h.tender()
    h.as_user(ALICE, now=t["awarded_at"] + 10)
    h.c.submit_delivery("t1", "https://example.com/delivery",
                        "installed", PIN_D, HASH_D)


def judge(h, page, llm=None, now=None):
    t = h.tender()
    stub.queue_judgement(gl, page, llm)
    h.as_user(DAVE, now=now or (t["awarded_at"] + 20))
    return h.c.judge_delivery("t1")


def hard(h):
    t = h.tender()
    return t["delivery_deadline"] + t["grace_secs"]


def awarded_submitted(h):
    h.awarded(); submit(h)


# 1
def test_expire_unjudged_refunds_buyer_once(h):
    awarded_submitted(h)
    before = h.credit(BUYER)
    h.as_user(DAVE, now=hard(h) + 1)
    assert h.c.expire_unjudged_delivery("t1") == "EXPIRED"
    assert h.credit(BUYER) == before + 9 * GEN
    assert h.credit(ALICE) == 0
    with pytest.raises(tp.gl.vm.UserError):
        h.c.expire_unjudged_delivery("t1")
    assert h.credit(BUYER) == before + 9 * GEN
    h.assert_conserved()


# 2
def test_expire_before_hard_deadline_rejected(h):
    awarded_submitted(h)
    h.as_user(DAVE, now=hard(h) - 1)
    with pytest.raises(tp.gl.vm.UserError):
        h.c.expire_unjudged_delivery("t1")


# 3
def test_expire_at_hard_deadline_rejected(h):
    awarded_submitted(h)
    h.as_user(DAVE, now=hard(h))
    with pytest.raises(tp.gl.vm.UserError):
        h.c.expire_unjudged_delivery("t1")


# 4
def test_expire_pin_mismatch_refunds_buyer(h):
    awarded_submitted(h)
    assert judge(h, PIN_PAGE) == "PIN_MISMATCH"
    before = h.credit(BUYER)
    h.as_user(DAVE, now=hard(h) + 1)
    assert h.c.expire_unjudged_delivery("t1") == "EXPIRED"
    assert h.credit(BUYER) == before + 9 * GEN
    assert h.credit(ALICE) == 0
    h.assert_conserved()


# 5
def test_expire_evidence_mismatch_refunds_buyer(h):
    awarded_submitted(h)
    assert judge(h, EVID_PAGE) == "EVIDENCE_MISMATCH"
    before = h.credit(BUYER)
    h.as_user(DAVE, now=hard(h) + 1)
    assert h.c.expire_unjudged_delivery("t1") == "EXPIRED"
    assert h.credit(BUYER) == before + 9 * GEN
    assert h.credit(ALICE) == 0


# 6
def test_settle_pin_mismatch_never_pays_winner(h):
    awarded_submitted(h)
    assert judge(h, PIN_PAGE) == "PIN_MISMATCH"
    h.as_user(DAVE, now=hard(h) + 1)
    with pytest.raises(tp.gl.vm.UserError):
        h.c.settle_inconclusive_delivery("t1")
    assert h.credit(ALICE) == 0


# 7
def test_settle_evidence_mismatch_never_pays_winner(h):
    awarded_submitted(h)
    assert judge(h, EVID_PAGE) == "EVIDENCE_MISMATCH"
    h.as_user(DAVE, now=hard(h) + 1)
    with pytest.raises(tp.gl.vm.UserError):
        h.c.settle_inconclusive_delivery("t1")
    assert h.credit(ALICE) == 0


# 8
def test_settle_fetch_error_keeps_split(h):
    awarded_submitted(h)
    assert judge(h, Exception("down")) == "FETCH_ERROR"
    h.as_user(DAVE, now=hard(h) + 1)
    h.c.settle_inconclusive_delivery("t1")
    assert h.credit(ALICE) == 9 * GEN // 2
    h.assert_conserved()


# 9
def test_settle_ai_error_keeps_split(h):
    awarded_submitted(h)
    assert judge(h, DELIVERY, Exception("model")) == "AI_ERROR"
    h.as_user(DAVE, now=hard(h) + 1)
    h.c.settle_inconclusive_delivery("t1")
    assert h.credit(ALICE) == 9 * GEN // 2


# 10
def test_expire_fetch_error_rejected_no_buyer_race(h):
    awarded_submitted(h)
    assert judge(h, Exception("down")) == "FETCH_ERROR"
    h.as_user(DAVE, now=hard(h) + 1)
    with pytest.raises(tp.gl.vm.UserError):
        h.c.expire_unjudged_delivery("t1")


# 11
def test_expire_ai_error_rejected_no_buyer_race(h):
    awarded_submitted(h)
    assert judge(h, DELIVERY, Exception("model")) == "AI_ERROR"
    h.as_user(DAVE, now=hard(h) + 1)
    with pytest.raises(tp.gl.vm.UserError):
        h.c.expire_unjudged_delivery("t1")


# 12
def test_mismatch_retry_after_page_restored_judges(h):
    awarded_submitted(h)
    assert judge(h, PIN_PAGE) == "PIN_MISMATCH"
    t = h.tender()
    out = judge(h, DELIVERY,
                {"delivered_percent": 100, "reason": "done"},
                now=t["awarded_at"] + 700)
    assert out == "JUDGED"
    assert h.credit(ALICE) == 9 * GEN
    h.as_user(DAVE, now=hard(h) + 1)
    with pytest.raises(tp.gl.vm.UserError):
        h.c.expire_unjudged_delivery("t1")
