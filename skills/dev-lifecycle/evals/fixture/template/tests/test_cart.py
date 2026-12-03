from pricing.cart import compute_total, subtotal

ITEMS = [{"price": 20.0, "qty": 2}, {"price": 10.0, "qty": 1}]


def test_subtotal():
    assert subtotal(ITEMS) == 50.0


def test_no_discounts():
    assert compute_total(ITEMS) == 50.0


def test_member_only():
    assert compute_total(ITEMS, member=True) == 45.0


def test_coupon_only():
    assert compute_total(ITEMS, coupon_percent=20) == 40.0
