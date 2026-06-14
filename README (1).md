# 📊 Portfolio Tracker

A Python script that reads an equity trade CSV, computes net holdings using **FIFO cost-basis matching**, fetches **live NSE prices** via `yfinance`, and outputs a formatted P&L report.

Built as part of the Technology Associate assignment.

---

## 📁 Files

| File | Description |
|------|-------------|
| `portfolio_tracker.py` | Main script |
| `Sample_Trade_file.txt` | Sample trade data (CSV) |
| `requirements.txt` | Python dependencies |

---

## ⚙️ Setup

```bash
# 1. Clone the repo
git clone https://github.com/your-username/portfolio-tracker
cd portfolio-tracker

# 2. Install dependencies
pip install -r requirements.txt
```

---

## 🚀 Usage

```bash
# Console table (default)
python portfolio_tracker.py --file Sample_Trade_file.txt

# Console table (default)
python portfolio_tracker.py --file Sample_Trade_file.txt

# Save as CSV
python portfolio_tracker.py --file Sample_Trade_file.txt --output csv

# Generate HTML report
python portfolio_tracker.py --file Sample_Trade_file.txt --output html
```

---

## 📊 Output Metrics

| Metric | Description |
|--------|-------------|
| Qty | Net open quantity after sells |
| Avg Cost (₹) | FIFO weighted average buy price |
| CMP (₹) | Current market price from Yahoo Finance |
| Invested (₹) | Total amount invested in open position |
| Curr Value (₹) | Current market value |
| Unrealised P&L (₹ & %) | Gain/loss on open position |
| Realised P&L (₹) | Gain/loss already booked via sells |
| Allocation (%) | Portfolio weight of each holding |

---

## 🧠 How It Works

1. **Load** the trade CSV into a Pandas DataFrame
2. **FIFO matching** — buy lots are queued per symbol; sell orders consume the oldest lots first, booking realised P&L
3. **Live prices** — open positions are priced using `yfinance` (`SYMBOL.NS` for NSE). Falls back to last buy price if network is unavailable
4. **Report** — outputs a formatted table, CSV, or HTML with full P&L breakdown

---

## 🤖 AI Assistance

AI was used to assist in building this project. Prompt used:

> "Build a Python portfolio tracker that reads a trade CSV with buy/sell entries, applies FIFO matching to compute net holdings and realised P&L, fetches live NSE prices using yfinance, and outputs a formatted table with qty, avg cost, CMP, unrealised P&L, realised P&L, and allocation %."

---

## 📦 Dependencies

- `pandas` — data processing
- `yfinance` — live market prices from Yahoo Finance
- `tabulate` — formatted console table output
