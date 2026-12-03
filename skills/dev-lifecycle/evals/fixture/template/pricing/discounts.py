"""Discount helpers. Percentages are whole numbers: 15 means 15 %."""

MEMBER_DISCOUNT = 10


def member_price(amount: float, member: bool) -> float:
    """Members pay MEMBER_DISCOUNT % less."""
    return amount * (100 - MEMBER_DISCOUNT) / 100 if member else amount


def apply_coupon(amount: float, coupon_percent: int) -> float:
    """A coupon takes coupon_percent % off."""
    return amount * (100 - coupon_percent) / 100 if coupon_percent else amount
