"""
Portfolio Tracker
=================
Reads a trade CSV, computes net holdings using FIFO, fetches live prices
via yfinance, and prints a formatted P&L report.

Usage:
    python portfolio_tracker.py --file Sample_Trade_file.txt [--output csv]

Arguments:
    --file    Path to trade CSV (default: Sample_Trade_file.txt)
    --output  Output format: table (default) | csv | html
"""

import argparse
import csv
import sys
from collections import defaultdict
from datetime import datetime
from io import StringIO

import pandas as pd
from tabulate import tabulate

# ── Optional live price fetch ────────────────────────────────────────────────
def fetch_live_prices(symbols):
    """
    Fetch latest market prices from Yahoo Finance (NSE).
    Falls back gracefully if the network is unavailable.
    """
    try:
        import yfinance as yf
        ns_symbols = [f"{s}.NS" for s in symbols]
        data = yf.download(
            tickers=" ".join(ns_symbols),
            period="1d",
            interval="1d",
            progress=False,
            auto_adjust=True,
        )
        prices = {}
        if isinstance(data.columns, pd.MultiIndex):
            close = data["Close"]
        else:
            # single ticker returns flat DataFrame
            close = data[["Close"]].rename(columns={"Close": ns_symbols[0]})

        for sym, ns in zip(symbols, ns_symbols):
            col = ns if ns in close.columns else close.columns[0]
            val = close[col].dropna()
            if not val.empty:
                prices[sym] = float(val.iloc[-1])
            else:
                prices[sym] = None
        return prices

    except Exception as exc:
        print(f"[WARN] Live price fetch failed ({exc}). Using last-trade price as fallback.\n",
              file=sys.stderr)
        return {}


# ── FIFO cost-basis engine ───────────────────────────────────────────────────
class FIFOLot:
    """Represents a single buy lot for FIFO matching."""
    def __init__(self, qty: int, price: float, date: str):
        self.qty = qty
        self.price = price
        self.date = date


def compute_holdings(trades_df: pd.DataFrame):
    """
    Apply FIFO matching to all trades.
    Returns:
        holdings  – dict[symbol -> {qty, avg_cost, realised_pnl}]
        lots      – dict[symbol -> list[FIFOLot]]   (open lots still held)
    """
    lots: dict[str, list[FIFOLot]] = defaultdict(list)
    realised: dict[str, float] = defaultdict(float)

    # Sort chronologically so FIFO is applied correctly
    df = trades_df.sort_values("Order Execution Time").copy()

    for _, row in df.iterrows():
        sym = row["Symbol"]
        qty = int(row["Quantity"])
        price = float(row["Price"])
        trade_type = row["Trade Type"].strip().lower()

        if trade_type == "buy":
            lots[sym].append(FIFOLot(qty, price, row["Trade Date"]))

        elif trade_type == "sell":
            remaining = qty
            while remaining > 0 and lots[sym]:
                lot = lots[sym][0]
                matched = min(lot.qty, remaining)
                realised[sym] += matched * (price - lot.price)
                lot.qty -= matched
                remaining -= matched
                if lot.qty == 0:
                    lots[sym].pop(0)

    # Summarise open holdings
    holdings: dict[str, dict] = {}
    for sym, open_lots in lots.items():
        total_qty = sum(l.qty for l in open_lots)
        if total_qty == 0:
            continue
        avg_cost = sum(l.qty * l.price for l in open_lots) / total_qty
        holdings[sym] = {
            "qty": total_qty,
            "avg_cost": avg_cost,
            "realised_pnl": realised.get(sym, 0.0),
            "open_lots": open_lots,
        }

    return holdings


# ── Report builder ───────────────────────────────────────────────────────────
def build_report(holdings: dict, live_prices: dict) -> pd.DataFrame:
    rows = []
    for sym, h in holdings.items():
        qty = h["qty"]
        avg_cost = h["avg_cost"]
        invested = qty * avg_cost

        # Use live price if available, otherwise use avg_cost (break-even placeholder)
        last_lot_price = h["open_lots"][-1].price  # latest buy price as last resort
        curr_price = live_prices.get(sym) or last_lot_price
        is_live = sym in live_prices and live_prices[sym] is not None

        curr_value = qty * curr_price
        unrealised_pnl = curr_value - invested
        unrealised_pct = (unrealised_pnl / invested * 100) if invested else 0

        rows.append({
            "Symbol": sym,
            "Qty": qty,
            "Avg Cost (₹)": round(avg_cost, 2),
            "CMP (₹)": round(curr_price, 2),
            "Price Source": "Live" if is_live else "Last Buy ⚠",
            "Invested (₹)": round(invested, 2),
            "Curr Value (₹)": round(curr_value, 2),
            "Unrealised P&L (₹)": round(unrealised_pnl, 2),
            "Unrealised P&L (%)": round(unrealised_pct, 2),
            "Realised P&L (₹)": round(h["realised_pnl"], 2),
        })

    df = pd.DataFrame(rows)

    # Allocation %
    total_value = df["Curr Value (₹)"].sum()
    df["Allocation (%)"] = (df["Curr Value (₹)"] / total_value * 100).round(2)

    return df


def print_summary(df: pd.DataFrame):
    total_invested = df["Invested (₹)"].sum()
    total_value = df["Curr Value (₹)"].sum()
    total_unrealised = df["Unrealised P&L (₹)"].sum()
    total_realised = df["Realised P&L (₹)"].sum()
    overall_pct = (total_unrealised / total_invested * 100) if total_invested else 0

    print("\n" + "═" * 60)
    print("  PORTFOLIO SUMMARY")
    print("═" * 60)
    print(f"  Total Invested       : ₹{total_invested:>12,.2f}")
    print(f"  Current Value        : ₹{total_value:>12,.2f}")
    print(f"  Unrealised P&L       : ₹{total_unrealised:>12,.2f}  ({overall_pct:+.2f}%)")
    print(f"  Realised P&L         : ₹{total_realised:>12,.2f}")
    print(f"  Total P&L            : ₹{total_unrealised + total_realised:>12,.2f}")
    print("═" * 60 + "\n")


# ── CLI ──────────────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(description="Portfolio Tracker")
    parser.add_argument("--file", default="Sample_Trade_file.txt",
                        help="Path to trade CSV file")
    parser.add_argument("--output", choices=["table", "csv", "html"],
                        default="table", help="Output format")
    args = parser.parse_args()

    # 1. Load trades
    try:
        trades = pd.read_csv(args.file)
    except FileNotFoundError:
        sys.exit(f"[ERROR] File not found: {args.file}")

    trades.columns = trades.columns.str.strip()

    # 2. FIFO holdings
    holdings = compute_holdings(trades)
    if not holdings:
        sys.exit("[INFO] No open holdings found after processing trades.")

    symbols = list(holdings.keys())
    print(f"[INFO] Open holdings: {symbols}")

    # 3. Fetch live prices
    print("[INFO] Fetching live prices from Yahoo Finance (NSE)…")
    live_prices = fetch_live_prices(symbols)

    # 4. Build report DataFrame
    report = build_report(holdings, live_prices)

    # 5. Output
    display_cols = [
        "Symbol", "Qty", "Avg Cost (₹)", "CMP (₹)", "Price Source",
        "Invested (₹)", "Curr Value (₹)",
        "Unrealised P&L (₹)", "Unrealised P&L (%)",
        "Realised P&L (₹)", "Allocation (%)",
    ]

    if args.output == "table":
        print("\n" + tabulate(report[display_cols], headers="keys",
                              tablefmt="fancy_grid", showindex=False))
        print_summary(report)

    elif args.output == "csv":
        out_path = "portfolio_report.csv"
        report[display_cols].to_csv(out_path, index=False)
        print(f"[INFO] Report saved to {out_path}")
        print(tabulate(report[display_cols], headers="keys",
                       tablefmt="simple", showindex=False))
        print_summary(report)

    elif args.output == "html":
        out_path = "portfolio_report.html"
        html = report[display_cols].to_html(index=False, border=1,
                                             classes="portfolio-table")
        styled = f"""<!DOCTYPE html>
<html>
<head>
  <title>Portfolio Report</title>
  <style>
    body {{ font-family: Arial, sans-serif; padding: 24px; background:#f7f7f7; }}
    h1   {{ color: #333; }}
    .portfolio-table {{ border-collapse: collapse; width: 100%; background:#fff; }}
    th   {{ background:#1a73e8; color:#fff; padding:10px; text-align:left; }}
    td   {{ padding:8px 10px; border-bottom:1px solid #ddd; }}
    tr:hover {{ background:#f0f4ff; }}
    .summary {{ margin-top:20px; background:#fff; padding:16px;
                border-radius:6px; max-width:400px; }}
  </style>
</head>
<body>
  <h1>📊 Portfolio Report</h1>
  <p>Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}</p>
  {html}
</body>
</html>"""
        with open(out_path, "w") as f:
            f.write(styled)
        print(f"[INFO] HTML report saved to {out_path}")
        print_summary(report)


if __name__ == "__main__":
    main()
