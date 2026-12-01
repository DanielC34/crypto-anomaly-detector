import math


THRESHOLD_PERCENT = 2.0


def calculate_change(previous_price, new_price):
    """Calculate percentage change between two positive, finite prices."""

    if isinstance(previous_price, bool) or not isinstance(previous_price, (int, float)):
        raise ValueError("Previous price must be a number")

    if isinstance(new_price, bool) or not isinstance(new_price, (int, float)):
        raise ValueError("New price must be a number")

    if not math.isfinite(previous_price):
        raise ValueError("Previous price must be finite")

    if not math.isfinite(new_price):
        raise ValueError("New price must be finite")

    if previous_price <= 0:
        raise ValueError("Previous price must be greater than zero")

    if new_price <= 0:
        raise ValueError("New price must be greater than zero")

    return ((new_price - previous_price) / previous_price) * 100


def is_anomaly(change_percent, threshold=THRESHOLD_PERCENT):
    """Determine whether a percentage change exceeds the threshold."""

    return abs(change_percent) > threshold


def is_valid_price(price):
    """Check whether a price is a positive, finite number."""

    return (
        isinstance(price, (int, float))
        and not isinstance(price, bool)
        and math.isfinite(price)
        and price > 0
    )