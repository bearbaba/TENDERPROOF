"""Deterministic scoring tests mirroring contracts/TenderProof.py arithmetic.
Run: python tests/test_scoring.py
The LLM judgement is exercised on studionet; everything the contract computes
from bounded scores is pinned here so reviewers can recompute awards.
"""
BPS = 10000

def clamp(value):
    try:
        n = int(value)
    except Exception:
        return 0
    return 0 if n < 0 else 100 if n > 100 else n

def eligible(compliance, risk):
    return compliance >= 60 and risk <= 80

def total_bps(quality, risk, price, lowest_price, quality_weight_bps):
    quality_score = (quality * 3 + (100 - risk)) // 4
    price_score = (lowest_price * 100) // price
    return (quality_weight_bps * quality_score + (BPS - quality_weight_bps) * price_score) // 100

def test_clamp():
    assert clamp(-5) == 0 and clamp(250) == 100 and clamp("x") == 0 and clamp(42) == 42

def test_eligibility_gate():
    assert eligible(60, 80)
    assert not eligible(59, 0)
    assert not eligible(100, 81)

def test_readme_worked_example():
    assert total_bps(90, 20, 9000, 6000, 7000) == 8070
    assert total_bps(70, 40, 6000, 6000, 7000) == 7690

def test_price_weight_extreme():
    assert total_bps(60, 50, 5000, 5000, 1000) > total_bps(100, 0, 10000, 5000, 1000)

def test_delivery_split_conserves_price():
    for price in (1, 999, 10000):
        for percent in (0, 1, 37, 99, 100):
            paid = price * percent // 100
            assert 0 <= paid <= price and paid + (price - paid) == price

if __name__ == "__main__":
    test_clamp(); test_eligibility_gate(); test_readme_worked_example()
    test_price_weight_extreme(); test_delivery_split_conserves_price()
    print("all scoring tests passed")
