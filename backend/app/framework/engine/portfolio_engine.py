from app.framework.engine.report_card import PortfolioReportCard


class PortfolioEngine:

    def __init__(self, framework):

        self.framework = framework

        self.report_card = PortfolioReportCard()

    def analyse(self, portfolio):

        report = self.report_card.generate(portfolio)

        return {

            "framework": self.framework["version"],

            "portfolio_size": len(portfolio),

            "report_card": report
        }