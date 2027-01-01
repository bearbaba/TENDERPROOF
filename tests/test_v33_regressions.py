"""v3.3 P0: mismatch history is sticky. A later FETCH_ERROR (incl.
HTTP 504) or AI_ERROR must not erase a PIN/EVIDENCE mismatch:
settle_inconclusive checks history, expire ends it refunding buyer.
Conclusive JUDGED after page restored still settles."""
import pytest
import stub_genlayer as stub
from test_tenderproof import (Harness, gl, tp, BUYER, ALICE, DAVE,
                              GEN, DELIVERY, PIN_D, HASH_D)

PIN_PAGE = b"<html><body>Nothing relevant here at all.</body></html>"
EVID_PAGE = (b"<html><body>Forty tablets installed, training "
             b"completed, but only ten units.</body></html>")
PAGE_504 = stub.WebResponse(body=b"gateway timeout", status=504)


@pytest.fixture()
def h():
    return Harness()


def setup_delivery(h):
    h.awarded()
    t = h.tender()
    h.as_user(ALICE, now=t["awarded_at"] + 10)
    h.c.submit_delivery("t1", "https://example.com/delivery",
                        "installed", PIN_D, HASH_D)
    return t


def judge(h, page, llm=None, offset=20):
    t = h.tender()
    stub.queue_judgement(gl, page, llm)
    h.as_user(DAVE, now=t["awarded_at"] + offset)
    return h.c.judge_delivery("t1")


def hard(h):
    t = h.tender()
    return t["delivery_deadline"] + t["grace_secs"]


# 1
def test_mismatch_then_504_settle_still_blocked(h):
    setup_delivery(h)
    assert judge(h, EVID_PAGE) == "EVIDENCE_MISMATCH"
    assert judge(h, PAGE_504, offset=700) == "FETCH_ERROR"
    h.as_user(DAVE, now=hard(h) + 1)
    with pytest.raises(tp.gl.vm.UserError):
        h.c.settle_inconclusive_delivery("t1")
    assert h.credit(ALICE) == 0


# 2
def test_mismatch_then_ai_error_settle_still_blocked(h):
    setup_delivery(h)
    assert judge(h, PIN_PAGE) == "PIN_MISMATCH"
    assert judge(h, DELIVERY, Exception("model"),
                 offset=700) == "AI_ERROR"
    h.as_user(DAVE, now=hard(h) + 1)
    with pytest.raises(tp.gl.vm.UserError):
        h.c.settle_inconclusive_delivery("t1")
    assert h.credit(ALICE) == 0


# 3
def test_mismatch_then_fetch_expire_refunds_buyer(h):
    setup_delivery(h)
    assert judge(h, PIN_PAGE) == "PIN_MISMATCH"
    assert judge(h, Exception("down"), offset=700) == "FETCH_ERROR"
    before = h.credit(BUYER)
    h.as_user(DAVE, now=hard(h) + 1)
    assert h.c.expire_unjudged_delivery("t1") == "EXPIRED"
    assert h.credit(BUYER) == before + 9 * GEN
    assert h.credit(ALICE) == 0
    h.assert_conserved()


# 4
def test_mismatch_then_ai_expire_refunds_buyer(h):
    setup_delivery(h)
    assert judge(h, EVID_PAGE) == "EVIDENCE_MISMATCH"
    assert judge(h, DELIVERY, Exception("model"),
                 offset=700) == "AI_ERROR"
    before = h.credit(BUYER)
    h.as_user(DAVE, now=hard(h) + 1)
    assert h.c.expire_unjudged_delivery("t1") == "EXPIRED"
    assert h.credit(BUYER) == before + 9 * GEN
    h.assert_conserved()


# 5
def test_fetch_then_mismatch_history_blocks_settle(h):
    setup_delivery(h)
    assert judge(h, PAGE_504) == "FETCH_ERROR"
    assert judge(h, EVID_PAGE, offset=700) == "EVIDENCE_MISMATCH"
    h.as_user(DAVE, now=hard(h) + 1)
    with pytest.raises(tp.gl.vm.UserError):
        h.c.settle_inconclusive_delivery("t1")
    assert h.c.expire_unjudged_delivery("t1") == "EXPIRED"
    assert h.credit(ALICE) == 0


# 6
def test_504_only_keeps_inconclusive_split(h):
    setup_delivery(h)
    assert judge(h, PAGE_504) == "FETCH_ERROR"
    d = h.tender()["delivery"]
    assert d["mismatch_seen"] is False
    h.as_user(DAVE, now=hard(h) + 1)
    h.c.settle_inconclusive_delivery("t1")
    assert h.credit(ALICE) == 9 * GEN // 2
    h.assert_conserved()


# 7
def test_mismatch_history_flag_and_log_persist(h):
    setup_delivery(h)
    assert judge(h, EVID_PAGE) == "EVIDENCE_MISMATCH"
    assert judge(h, PAGE_504, offset=700) == "FETCH_ERROR"
    d = h.tender()["delivery"]
    assert d["judge_status"] == "FETCH_ERROR"
    assert d["mismatch_seen"] is True
    assert d["judge_history"] == ["EVIDENCE_MISMATCH", "FETCH_ERROR"]


# 8
def test_mismatch_then_restored_judged_settles(h):
    setup_delivery(h)
    assert judge(h, PIN_PAGE) == "PIN_MISMATCH"
    out = judge(h, DELIVERY,
                {"delivered_percent": 100, "reason": "done"},
                offset=700)
    assert out == "JUDGED"
    assert h.credit(ALICE) == 9 * GEN
    h.as_user(DAVE, now=hard(h) + 1)
    with pytest.raises(tp.gl.vm.UserError):
        h.c.expire_unjudged_delivery("t1")
    with pytest.raises(tp.gl.vm.UserError):
        h.c.settle_inconclusive_delivery("t1")
