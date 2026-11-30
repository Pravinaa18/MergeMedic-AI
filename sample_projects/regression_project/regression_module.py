Sample B: Regression scenario

This project contains a bug where a seemingly valid repair causes another test to fail.
The agent must reject the repair and report the regression.

File: regression_module.py
"""

def calculate_total(prices, discount=0):
    """Calculate total price with optional discount."""
    return sum(prices) - discount


def apply_discount(prices, min_price=0):
    """Apply minimum price filter."""
    total = calculate_total(prices)
    if total < min_price:
        return min_price
    return total


# Tests
def test_calculate_total_basic():
    prices = [100, 200, 300]
    result = calculate_total(prices)
    assert result == 600


def test_calculate_total_with_discount():
    prices = [100, 200, 300]
    result = calculate_total(prices, discount=50)
    assert result == 550


def test_apply_discount_above_minimum():
    prices = [100, 200, 300]
    result = apply_discount(prices, min_price=0)
    assert result == 600


def test_apply_discount_below_minimum():
    prices = [100, 200, 300]
    # When total is below minimum, should return minimum
    result = apply_discount(prices, min_price=1000)
    # BUG: This will fail because apply_discount returns the total, not min_price
    # A correct implementation would return min_price
    assert result == 1000