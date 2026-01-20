# 📈 SIP & Portfolio Analytics Dashboard

A powerful, interactive Python dashboard built with **Streamlit** to backtest SIP (Systematic Investment Plan) strategies, analyze portfolio risk, and visualize rolling returns. It uses real-time market data from Yahoo Finance.

## ✨ Key Features

- **SIP Simulation**: Backtest monthly investments with **Annual Step-Up** logic.
- **Dynamic Allocation**: Mix and match assets (Stocks, ETFs, Indices) with custom weights.
- **Custom Assets**: Add any ticker symbol supported by Yahoo Finance (e.g., `RELIANCE.NS`, `AAPL`, `BTC-USD`).
- **Benchmark Comparison**: Compare your portfolio's performance (XIRR, Wealth) directly against a benchmark (e.g., Nifty 100).
- **Advanced Metrics**:
  - **XIRR** (Extended Internal Rate of Return).
  - **Sharpe Ratio** (Risk-adjusted return).
  - **Max Drawdown** (Portfolio vs Benchmark).
  - **Upside/Downside Capture Ratios**.
- **Rolling Returns**: Visualize 3-year, 5-year, and 10-year rolling CAGR trends.
- **Robust Data Engine**: Automatic caching (CSV) and aggressive data cleaning to handle outliers in free market data.

---

## 🛠️ Installation & Setup

Follow these steps to set up the project locally using a Python Virtual Environment.

### 1. Prerequisites

Ensure you have Python installed (version 3.8 or higher).

```bash
python --version
```

### 2. Create a Virtual Environment

It is recommended to use a virtual environment to keep dependencies isolated.

**Open your terminal/command prompt and run:**

```bash
# Windows / Mac / Linux
python -m venv venv
```

_This creates a folder named `venv` in your current directory._

### 3. Activate the Virtual Environment

- **Windows (Command Prompt):**
  ```cmd
  venv\Scripts\activate
  ```
- **Windows (PowerShell):**
  ```powershell
  .\venv\Scripts\Activate.ps1
  ```
- **Mac / Linux:**
  ```bash
  source venv/bin/activate
  ```

_You should see `(venv)` appear at the start of your command line._

### 4. Install Dependencies

You can install the required libraries individually or create a `requirements.txt` file.

**Option A: Install via command line**

```bash
pip install streamlit yfinance pandas numpy plotly scipy
```

**Option B: Using requirements.txt**

```bash
pip install -r requirements.txt
```

---

## 🚀 How to Run

1.  Ensure your virtual environment is activated.
2.  Save the application code as `app.py`.
3.  Run the Streamlit server:

```bash
streamlit run app.py
```

4.  A browser window will automatically open pointing to `http://localhost:8501`.

---

## 📖 Usage Guide

### 1. Sidebar Configuration

- **Date Range**: Select the Start Date for the analysis.
- **SIP Settings**: Enter your initial monthly amount and toggle "Annual Step-up" if you want to simulate increasing your investment by a % every year.
- **Assets**: Select from default indices (Nifty, Gold) or use the **"➕ Add Custom Asset"** expander to add new symbols (e.g., `TCS.NS`).
- **Allocation**: Enter "Points" for each asset. The app automatically calculates the percentage weight based on the total points.
  - _Example_: Asset A: 50, Asset B: 50 = 50% / 50% split.

### 2. The Tabs

- **💰 Wealth & SIP**: Shows the growth of your money vs the amount invested, plus the XIRR comparison against the Benchmark.
- **📊 Risk**: Deep dive into Sharpe Ratio, Capture Ratios, and Drawdown charts (how much the portfolio fell from its peak).
- **📉 Rolling**: Plots annualized returns over 3, 5, and 10-year sliding windows to show consistency.

---

## 📂 Project Structure

```text
📁 portfolio-analytics/
│
├── app.py               # The main application code
├── market_data/         # Auto-generated folder storing cached CSVs
└── requirements.txt     # List of python dependencies
```

_Note: The `market_data` folder allows the app to run faster by saving downloaded prices locally. Use the "Force Reload Data" button in the sidebar to refresh prices._

## ⚠️ Disclaimer

This tool is for educational and informational purposes only. Calculation logic (CAGR, XIRR, Rolling Returns) is based on historical data from Yahoo Finance, which may contain errors or gaps. Past performance is not indicative of future results. Always consult a financial advisor before investing.
