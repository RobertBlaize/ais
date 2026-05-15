# ----------------------------------------------------------
# SECTORS / BONDS / RISK-FREE / MARKET INDEX / VOLATILITY / DERIVATIVES PROXIES
# ----------------------------------------------------------
ETF_GROUPS = {
    # Risk-free (0–3 month Treasuries)
    "risk_free": [
        ("SGOV", "Risk-free", "0–3 Month Treasury ETF"),
        ("BIL", "Risk-free", "1–3 Month Treasury ETF"),
        ("SHV", "Risk-free", "Short-Term Treasury ETF"),
    ],

    # Bonds (Treasuries of all maturities + corporates)
    "bonds": [
        # Short-term Treasuries
        ("SHY", "Bond", "1–3 Year Treasury ETF"),
        ("VGSH", "Bond", "Vanguard Short-Term Treasury ETF"),

        # Intermediate-term Treasuries
        ("IEF", "Bond", "7–10 Year Treasury ETF"),
        ("VGIT", "Bond", "Vanguard Intermediate Treasury ETF"),

        # Long-term Treasuries
        ("TLT", "Bond", "20+ Year Treasury ETF"),
        ("VGLT", "Bond", "Vanguard Long-Term Treasury ETF"),

        # Broad and Corporate Bonds
        ("BND", "Bond", "Total U.S. Bond Market ETF"),
        ("LQD", "Bond", "Investment Grade Corporate Bond ETF"),
        ("HYG", "Bond", "High Yield Corporate Bond ETF"),
    ],

    # Sector ETFs (S&P 500 sectors)
    "sectors": [
        ("XLE", "Sector", "Energy ETF"),
        ("XLF", "Sector", "Financial ETF"),
        ("XLK", "Sector", "Technology ETF"),
        ("XLV", "Sector", "Health Care ETF"),
        ("XLY", "Sector", "Consumer Discretionary ETF"),
        ("XLI", "Sector", "Industrial ETF"),
        ("XLP", "Sector", "Consumer Staples ETF"),
        ("XLU", "Sector", "Utilities ETF"),
        ("XLC", "Sector", "Communication Services ETF"),
        ("XLRE", "Sector", "Real Estate ETF"),
        ("XLB", "Sector", "Materials ETF"),
    ],

    # Market Index proxy
    "market_index": [
        ("SPY", "Market Index", "S&P 500 ETF"),
    ],

    # Volatility instruments / proxies
    "volatility": [
        ("^VIX", "Volatility Index", "CBOE Volatility Index"),
    ],

    # Futures proxies available in Yahoo Finance
    "futures_hedges": [
        ("ES=F", "Equity Index Future", "E-mini S&P 500 Futures"),
        ("ZN=F", "Rate Future", "10-Year Treasury Note Futures"),
        ("ZB=F", "Rate Future", "30-Year Treasury Bond Futures"),
    ],
}

# Underlyings whose option chains we may want for Greek-aware hedging.
OPTION_UNDERLYINGS = ["SPY", "XLK", "XLF", "XLE", "XLV", "XLY"]


RISK_FREE_TICKERS = tuple(ticker for ticker, _, _ in ETF_GROUPS["risk_free"])
INDICATOR_TICKERS = ("^VIX",)
FUTURES_PROXY_TICKERS = tuple(ticker for ticker, _, _ in ETF_GROUPS["futures_hedges"])
TRADABLE_ETF_GROUPS = ("bonds", "sectors", "market_index")
TRADABLE_ETF_TICKERS = tuple(
    ticker
    for group_name in TRADABLE_ETF_GROUPS
    for ticker, _, _ in ETF_GROUPS[group_name]
)


def tickers_for_universe(universe: str) -> list[str] | None:
    if universe == "all":
        return None
    if universe == "tradable-etfs":
        return list(TRADABLE_ETF_TICKERS)
    raise ValueError(f"unknown universe: {universe}")

if __name__ == "__main__":
    for group_name, etfs in ETF_GROUPS.items():
        print(f"\n{group_name.upper()}:")
        for ticker, category, description in etfs:
            print(f"  {ticker} - {category} - {description}")
