"""Totals printed on quotes and invoices."""

from .cart import subtotal
from .discounts import apply_coupon, member_price


def quote_total(items, coupon_percent=0, member=False, shipping=0.0):
    """Discounted goods plus shipping, rounded to cents."""
    goods = member_price(subtotal(items), member)
    goods = apply_coupon(goods, coupon_percent)
    if member and coupon_percent:
        goods = apply_coupon(goods, coupon_percent)
    return round(goods + shipping, 2)
