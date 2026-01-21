# 📈 Portfolio Analytics & SIP Backtester

A professional-grade investment dashboard built with **Streamlit** to backtest strategies, analyze risk, and visualize long-term performance against benchmarks. It uses real-time market data from Yahoo Finance with advanced data cleaning to ensure accuracy.

## ✨ Key Features

### 1. 💰 Advanced SIP Simulation

- **Step-Up SIP**: Simulate real-world scenarios with annual percentage step-ups (e.g., increase investment by 10% every year).
- **XIRR Comparison**: Real-time calculation of Extended Internal Rate of Return for both your Portfolio and the Benchmark.
- **Smart Delta**: Automatically tells you if you are _Outperforming_ or _Underperforming_ the benchmark and by how much.
- **Dual Wealth Charts**: Visualizes "Portfolio Growth" and "Benchmark Growth" side-by-side.

### 2. 📅 Yearly Performance Scorecard

- **Grouped Bar Charts**: Compare Portfolio vs Benchmark returns for every calendar year.
- **Win/Loss Counter**: instantly see in how many years your strategy beat the market (e.g., _"Years Portfolio Won: 8 / 10"_).

### 3. 📊 Deep Risk Analysis

- **Correlation Matrix**: Heatmap to check if your assets are diversified or moving in lockstep.
- **Risk Metrics**:
  - **Sharpe Ratio**: Risk-adjusted returns.
  - **Max Drawdown**: Visualizes the worst fall from peak for both Portfolio and Benchmark.
  - **Capture Ratios**: Upside (how much of the bull market you caught) and Downside (how much of the crash you suffered).

### 4. 📉 Rolling Returns

- **Trend Analysis**: Plots 3-year, 5-year, and 10-year rolling CAGR lines.
- **Averages**: Displays the average rolling return for each period to set realistic expectations.

### 5. 🛠️ Robust Data Engine

- **Dynamic Assets**: Add **ANY** stock or ETF from Yahoo Finance (e.g., `TCS.NS`, `RELIANCE.NS`, `VTI`) via the sidebar.
- **Smart Caching**: Caches data locally (`market_data/*.csv`) and only re-downloads if data is older than 3 days.
- **Outlier Cleaning**: Uses a statistical Rolling Median filter to remove "bad ticks" (fake spikes/drops) common in free financial data.

---

## 🛠️ Installation & Setup

### 1. Prerequisites

- Python 3.8 or higher.

### 2. Set up Virtual Environment

It is highly recommended to use a virtual environment.

**Windows:**

```cmd
python -m venv venv
venv\Scripts\activate
```

**Mac / Linux:**

```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install Dependencies

Create a file named `requirements.txt` with the contents below, or install directly.

**requirements.txt**

```text
streamlit
yfinance
pandas
numpy
plotly
scipy
```

**Install command:**

```bash
pip install -r requirements.txt
```

---

## 🚀 How to Run

1.  Save the application code as `app.py`.
2.  Run the Streamlit server:

```bash
streamlit run app.py
```

3.  The dashboard will open in your browser at `http://localhost:8501`.

---

## 📖 Usage Guide

### 1. Configuration (Sidebar)

- **Dates**: Choose your Start Date (Analysis goes from Start Date to Today).
- **SIP Settings**: Set your initial amount. Check **"Enable Annual Step-up"** to add a yearly percentage increase.
- **Assets**:
  - Select from default indices.
  - **Add Custom**: Open the "➕ Add Custom Asset" expander. Enter a Name (e.g., `Reliance`) and Symbol (e.g., `RELIANCE.NS`). _Note: For Indian stocks, always add `.NS` suffix._
- **Allocation**: Enter points for each asset.
  - _Example_: Asset A: `50`, Asset B: `50` -> 50% each.
  - _Example_: Asset A: `1`, Asset B: `2` -> 33% / 66% split.
- **Benchmark**: Choose which asset from your selection acts as the comparison baseline.

### 2. Force Reload

If you suspect the data is outdated or corrupted, click **"Force Reload All Data"** in the sidebar to redownload fresh data from Yahoo Finance.

---

## 📂 Project Structure

```text
📁 portfolio-analytics/
│
├── app.py                # Main application code
├── market_data/          # CSV files are cached here automatically
└── requirements.txt      # Dependencies
```

## ⚠️ Important Note on Data

This tool uses `yfinance`, which pulls data from Yahoo Finance.

1.  **Ticker Symbols**: Ensure you use the correct suffix.
    - India (NSE): `RELIANCE.NS`, `TCS.NS`, `GOLDBEES.NS`
    - USA: `AAPL`, `MSFT`, `VTI`
2.  **Data Quality**: While the app has a robust cleaning engine, free data sources may occasionally have gaps or missing days. The app automatically fills gaps (`ffill`) to allow for continuous calculations.

---

## 📝 Disclaimer

_This tool is for educational purposes only. Past performance does not guarantee future returns. The calculations (XIRR, CAGR) are approximations based on available historical data. Always consult a financial advisor._
