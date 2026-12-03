from pricing.invoice import quote_total

ITEMS = [{"price": 20.0, "qty": 2}, {"price": 10.0, "qty": 1}]


def test_quote_adds_shipping():
    assert quote_total(ITEMS, shipping=5.0) == 55.0
