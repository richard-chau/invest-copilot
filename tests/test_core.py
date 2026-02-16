from src.core import core

def test_risk_check_pass():
    # Within limits
    assert core.risk_check(amount=1000, daily_pnl=0) is True

def test_risk_check_fail_amount():
    # Exceeds $5000 limit
    assert core.risk_check(amount=6000, daily_pnl=0) is False

def test_risk_check_fail_pnl():
    # Exceeds -$500 daily loss
    assert core.risk_check(amount=100, daily_pnl=-600) is False
