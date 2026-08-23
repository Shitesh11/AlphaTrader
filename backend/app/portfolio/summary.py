from app.portfolio.metrics import portfolio_metrics
from app.portfolio.valuation import calculate_position


def build_summary(holdings):

    positions = []

    for holding in holdings:
        positions.append(calculate_position(holding))

    metrics = portfolio_metrics(positions)

    return {
        "positions": positions,
        **metrics,
    }
