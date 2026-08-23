def portfolio_metrics(positions):

    invested = sum(position["invested"] for position in positions)

    value = sum(position["current_value"] for position in positions)

    profit = value - invested

    if invested == 0:
        portfolio_return = 0
    else:
        portfolio_return = round((profit / invested) * 100, 2)

    return {
        "investment": invested,
        "portfolio_value": value,
        "profit": profit,
        "return": portfolio_return,
    }
