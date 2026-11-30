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
    result = apply_discount(prices, min_price=1000)
    assert result == 1000