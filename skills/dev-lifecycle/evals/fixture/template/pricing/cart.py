"""Checkout totals."""

from .discounts import apply_coupon, member_price


def subtotal(items):
    return sum(item["price"] * item["qty"] for item in items)


def compute_total(items, coupon_percent=0, member=False):
    """Total charged at checkout, rounded to cents."""
    total = member_price(subtotal(items), member)
    total = apply_coupon(total, coupon_percent)
    if member and coupon_percent:
        # members get their coupon on top of the member price
        total = apply_coupon(total, coupon_percent)
    return round(total, 2)
