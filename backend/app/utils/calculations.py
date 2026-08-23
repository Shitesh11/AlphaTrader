def calculate_average_price(
    old_qty: int,
    old_avg: float,
    buy_qty: int,
    buy_price: float,
) -> float:
    """
    Calculate weighted average price.
    """

    total_cost = (old_qty * old_avg) + (buy_qty * buy_price)
    total_qty = old_qty + buy_qty

    if total_qty == 0:
        return 0

    return total_cost / total_qty
