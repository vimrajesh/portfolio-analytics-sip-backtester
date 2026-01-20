import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import plotly.express as px
from datetime import datetime, date
import os
from scipy import optimize

# -----------------------------------------------------------------------------
# CONFIGURATION
# -----------------------------------------------------------------------------
DATA_FOLDER = 'market_data'

# Default Built-in Tickers
DEFAULT_TICKERS = {
    "GOLDBEES": "GOLDBEES.NS",
    "NIFTY100": "^CNX100", 
    "NIFTYMIDCAP150 (Proxy: Midcap 50)": "^NSEMDCP50", 
    "NIFTYSMLCAP250 (Proxy: Smallcap 100)": "^CNXSC"
}

if not os.path.exists(DATA_FOLDER):
    os.makedirs(DATA_FOLDER)

# -----------------------------------------------------------------------------
# MATH ENGINE
# -----------------------------------------------------------------------------

def xirr(cashflows, dates):
    """Calculates Internal Rate of Return (XIRR)."""
    if len(cashflows) != len(dates): return 0
    start_date = dates[0]
    days = np.array([(d - start_date).days for d in dates])
    
    def xnpv(rate, cashflows, days):
        if rate <= -1.0: return float('inf')
        return np.sum(cashflows / ((1 + rate) ** (days / 365.25)))

    try:
        return optimize.newton(lambda r: xnpv(r, cashflows, days), 0.1)
    except:
        return 0.0

def calculate_drawdown(series):
    """Calculates Drawdown Series and Max Drawdown %"""
    comp_ret = (1 + series).cumprod()
    peak = comp_ret.cummax()
    drawdown = (comp_ret - peak) / peak
    max_dd = drawdown.min() * 100
    return drawdown * 100, max_dd

def calculate_rolling_returns(series, years_list=[3, 5, 10]):
    """Calculates Rolling CAGR."""
    results = pd.DataFrame(index=series.index)
    for yrs in years_list:
        window = int(252 * yrs)
        if len(series) > window:
            start_values = series.shift(window)
            rolling_cagr = (series / start_values) ** (1 / yrs) - 1
            results[f'{yrs} Year'] = rolling_cagr * 100
        else:
            results[f'{yrs} Year'] = np.nan
    return results.dropna(how='all')

def calculate_sharpe(daily_returns, risk_free_rate=0.06):
    """Annualized Sharpe Ratio"""
    if daily_returns.empty or daily_returns.std() == 0: return 0
    ann_vol = daily_returns.std() * np.sqrt(252)
    ann_ret = (1 + daily_returns.mean())**252 - 1
    return (ann_ret - risk_free_rate) / ann_vol

# -----------------------------------------------------------------------------
# DATA CLEANING & FETCHING
# -----------------------------------------------------------------------------

def clean_outliers(series, threshold=0.20):
    """Aggressive cleaning for Index data."""
    series = series.copy()
    series[series < 5.0] = np.nan
    series = series.ffill()
    
    for _ in range(2):
        pct = series.pct_change()
        is_outlier = (pct > threshold) | (pct < -threshold)
        if is_outlier.any():
            series.loc[is_outlier] = np.nan
            series = series.ffill()
    return series

def get_data(symbol, force_update=False):
    # Sanitize symbol for filename
    safe_sym = symbol.replace('^', '').replace('=', '').replace(':', '').split(' ')[0]
    path = os.path.join(DATA_FOLDER, f"{safe_sym}.csv")
    
    series = pd.Series(dtype=float)

    if os.path.exists(path) and not force_update:
        try:
            df = pd.read_csv(path, index_col=0, parse_dates=True)
            if not df.empty: series = df['Close']
        except: pass

    if series.empty:
        try:
            # Download from Yahoo
            data = yf.download(symbol, start="2000-01-01", progress=False, auto_adjust=False)
            if not data.empty:
                if isinstance(data.columns, pd.MultiIndex):
                    data.columns = data.columns.droplevel(1)
                col = 'Adj Close' if 'Adj Close' in data.columns else 'Close'
                if col in data.columns:
                    series = data[col]
                    series.to_frame(name='Close').to_csv(path)
        except: return pd.Series(dtype=float)
            
    if series.empty: return series

    series = series.replace(0, np.nan).ffill()
    series = clean_outliers(series)
    series.index = series.index.normalize()
    return series

def fetch_aligned_data(ticker_dict, selected_keys, force=False):
    combined = pd.DataFrame()
    for name in selected_keys:
        symbol = ticker_dict[name]
        series = get_data(symbol, force)
        if not series.empty:
            series.name = name
            combined = combined.join(series, how='outer')
            
    if combined.empty: return combined
    return combined.ffill()

# -----------------------------------------------------------------------------
# UI
# -----------------------------------------------------------------------------
st.set_page_config(page_title="Portfolio Analytics", layout="wide")
st.title("📈 Portfolio Analytics (Step-Up SIP)")

if st.sidebar.button("Force Reload Data"): st.session_state['force'] = True
else: st.session_state['force'] = False

# --- DYNAMIC TICKER LOGIC ---
if 'custom_tickers' not in st.session_state:
    st.session_state['custom_tickers'] = {}

with st.sidebar.expander("➕ Add Custom Asset"):
    st.caption("E.g. Name: Reliance, Symbol: RELIANCE.NS")
    c_name = st.text_input("Asset Name")
    c_sym = st.text_input("Yahoo Symbol")
    
    col_add, col_clear = st.columns(2)
    if col_add.button("Add Asset"):
        if c_name and c_sym:
            st.session_state['custom_tickers'][c_name] = c_sym
            st.success(f"Added {c_name}")
            st.rerun() # Refresh to update list
        else:
            st.error("Name and Symbol required")
            
    if col_clear.button("Clear Custom"):
        st.session_state['custom_tickers'] = {}
        st.rerun()

# Merge Default + Custom
ALL_TICKERS = {**DEFAULT_TICKERS, **st.session_state['custom_tickers']}

# --- INPUTS ---
st.sidebar.write("---")
start_d = st.sidebar.date_input("Start Date", date(2010, 1, 1))

st.sidebar.subheader("SIP Settings")
sip_amt_initial = st.sidebar.number_input("Initial Monthly SIP", value=10000)
enable_step_up = st.sidebar.checkbox("Enable Annual Step-up?")
step_up_pct = st.sidebar.number_input("Step-up % (Annual)", value=10.0, step=1.0) if enable_step_up else 0.0

options = list(ALL_TICKERS.keys())
selected = st.sidebar.multiselect("Select Assets", options, default=["NIFTY100", "GOLDBEES"])

if not selected: st.stop()

st.sidebar.subheader("Allocation (Points)")
weights_raw = {}
col1, col2 = st.sidebar.columns(2)

for i, k in enumerate(selected):
    col = col1 if i % 2 == 0 else col2
    default_val = float(100.0 / len(selected))
    with col:
        weights_raw[k] = st.number_input(f"{k}", min_value=0.0, value=default_val, format="%.2f")

total_w = sum(weights_raw.values())
st.sidebar.write(f"**Total Points:** {total_w:.2f}")

if total_w == 0: 
    st.sidebar.error("Total allocation > 0 needed")
    st.stop()
    
weights = {k: v/total_w for k,v in weights_raw.items()}

# Pie Chart
st.sidebar.plotly_chart(px.pie(names=weights.keys(), values=weights.values(), hole=0.4), use_container_width=True)

benchmark_name = st.sidebar.selectbox("Benchmark", selected, index=0)

if st.button("Run Analysis"):
    # Fetch using ALL_TICKERS
    raw_df = fetch_aligned_data(ALL_TICKERS, selected, st.session_state['force'])
    
    if raw_df.empty: st.error("No data."); st.stop()
        
    df_clean = raw_df.dropna()
    if df_clean.empty: st.error("No overlapping history."); st.stop()

    # Calculate Returns (Full History for Rolling)
    daily_rets_full = df_clean.pct_change().dropna()
    port_ret_full = (daily_rets_full * [weights[c] for c in df_clean.columns]).sum(axis=1)
    port_idx_full = (1 + port_ret_full).cumprod() * 100

    # Slice for Display
    mask_disp = daily_rets_full.index.date >= start_d
    if not any(mask_disp): st.error("Start date is after available data."); st.stop()

    ret_disp = daily_rets_full.loc[mask_disp]
    port_ret_disp = port_ret_full.loc[mask_disp]
    price_disp = df_clean.loc[df_clean.index.date >= start_d]

    # --- SIP CALCULATION (DUAL: PORTFOLIO & BENCHMARK) ---
    sip_df = price_disp.resample('M').last()
    
    log = []
    cfs = [] 
    dates = []
    invested = 0.0
    
    # Trackers
    units_port = {t:0.0 for t in df_clean.columns}
    units_bench = 0.0
    
    current_monthly_sip = sip_amt_initial
    
    for month_idx, (d, row) in enumerate(sip_df.iterrows()):
        
        if enable_step_up and month_idx > 0 and month_idx % 12 == 0:
            current_monthly_sip = current_monthly_sip * (1 + step_up_pct/100)
            
        inv_port, val_port = 0, 0
        
        # 1. Invest in Portfolio
        for t in df_clean.columns:
            p = row[t]
            if pd.notna(p) and p > 0:
                amt = current_monthly_sip * weights[t]
                units_port[t] += amt/p
                inv_port += amt
                val_port += units_port[t]*p
        
        # 2. Invest in Benchmark
        bench_price = row[benchmark_name]
        val_bench = 0
        if pd.notna(bench_price) and bench_price > 0:
            units_bench += current_monthly_sip / bench_price
            val_bench = units_bench * bench_price
        
        invested += current_monthly_sip
        
        log.append({
            'Date': d, 
            'Invested': invested, 
            'Port_Value': val_port, 
            'Bench_Value': val_bench,
            'Monthly_SIP': current_monthly_sip
        })
        cfs.append(-current_monthly_sip)
        dates.append(d)
        
    res = pd.DataFrame(log).set_index('Date')
    
    # --- XIRR ---
    xirr_port, xirr_bench = 0, 0
    if not res.empty and len(res) > 1:
        cfs_port = cfs.copy(); cfs_port[-1] += res['Port_Value'].iloc[-1]
        xirr_port = xirr(np.array(cfs_port), dates)
        
        cfs_bench = cfs.copy(); cfs_bench[-1] += res['Bench_Value'].iloc[-1]
        xirr_bench = xirr(np.array(cfs_bench), dates)

    # --- RISK ---
    bench_ret_disp = ret_disp[benchmark_name]
    risk_df = pd.concat([port_ret_disp, bench_ret_disp], axis=1).dropna()
    risk_df.columns = ['Port', 'Bench']
    
    if not risk_df.empty:
        up = risk_df[risk_df['Bench'] > 0]
        upside = (up['Port'].mean()/up['Bench'].mean())*100 if not up.empty else 0
        dn = risk_df[risk_df['Bench'] < 0]
        downside = (dn['Port'].mean()/dn['Bench'].mean())*100 if not dn.empty else 0
        sharpe = calculate_sharpe(risk_df['Port'])
        dd_port, max_dd_port = calculate_drawdown(risk_df['Port'])
        dd_bench, max_dd_bench = calculate_drawdown(risk_df['Bench'])
    else:
        upside, downside, sharpe, max_dd_port, max_dd_bench = 0,0,0,0,0
        dd_port = pd.Series()

    # --- ROLLING ---
    roll_full = calculate_rolling_returns(port_idx_full, [3,5,10])
    roll_disp = roll_full[roll_full.index.date >= start_d]
    
    bench_ret_full = daily_rets_full[benchmark_name]
    bench_idx_full = (1 + bench_ret_full).cumprod() * 100
    bench_roll_full = calculate_rolling_returns(bench_idx_full, [3,5,10])
    bench_roll_disp = bench_roll_full[bench_roll_full.index.date >= start_d]

    # --- DISPLAY ---
    t1, t2, t3 = st.tabs(["💰 Wealth & SIP", "📊 Risk", "📉 Rolling"])
    
    with t1:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Total Invested", f"₹{invested:,.0f}")
        c2.metric("Portfolio Value", f"₹{res['Port_Value'].iloc[-1]:,.0f}" if not res.empty else "0")
        c3.metric("Portfolio XIRR", f"{xirr_port*100:.2f}%")
        c4.metric("Benchmark XIRR", f"{xirr_bench*100:.2f}%", delta=f"{(xirr_port-xirr_bench)*100:.2f}%")
        
        if enable_step_up:
            st.caption(f"Includes {step_up_pct}% annual step-up. Final monthly installment: ₹{current_monthly_sip:,.0f}")

        if not res.empty:
            st.subheader("Your Portfolio Growth")
            fig = go.Figure()
            fig.add_trace(go.Scatter(x=res.index, y=res['Invested'], name='Invested', line=dict(dash='dash', color='grey')))
            fig.add_trace(go.Scatter(x=res.index, y=res['Port_Value'], name='Portfolio Value', fill='tonexty', line=dict(color='green')))
            st.plotly_chart(fig, use_container_width=True)
            
            st.write("---")
            st.subheader(f"Benchmark Growth ({benchmark_name})")
            fig_b = go.Figure()
            fig_b.add_trace(go.Scatter(x=res.index, y=res['Invested'], name='Invested', line=dict(dash='dash', color='grey')))
            fig_b.add_trace(go.Scatter(x=res.index, y=res['Bench_Value'], name='Benchmark Value', fill='tonexty', line=dict(color='blue')))
            st.plotly_chart(fig_b, use_container_width=True)

    with t2:
        c1, c2, c3, c4, c5 = st.columns(5)
        c1.metric("Sharpe", f"{sharpe:.2f}")
        c2.metric("Max DD (Port)", f"{max_dd_port:.2f}%")
        c3.metric("Max DD (Bench)", f"{max_dd_bench:.2f}%")
        c4.metric("Upside", f"{upside:.0f}")
        c5.metric("Downside", f"{downside:.0f}")
        
        if not dd_port.empty:
            fig = go.Figure()
            fig.add_trace(go.Scatter(x=dd_port.index, y=dd_port, name='Portfolio', fill='tozeroy'))
            fig.add_trace(go.Scatter(x=dd_bench.index, y=dd_bench, name='Benchmark', line=dict(color='red', dash='dot')))
            st.plotly_chart(fig, use_container_width=True)

    with t3:
        st.subheader("Portfolio Rolling CAGR")
        if roll_disp.dropna(how='all').empty: st.warning("Insufficient data.")
        else:
            fig = px.line(roll_disp, title="Portfolio Rolling Returns", labels={'value':'CAGR %'})
            fig.add_hline(y=0, line_color='red')
            st.plotly_chart(fig, use_container_width=True)

        st.write("---")
        st.subheader(f"Benchmark Rolling CAGR ({benchmark_name})")
        if bench_roll_disp.dropna(how='all').empty: st.warning("Insufficient data.")
        else:
            fig_b = px.line(bench_roll_disp, title=f"Benchmark Rolling Returns: {benchmark_name}", labels={'value':'CAGR %'})
            fig_b.add_hline(y=0, line_color='red')
            st.plotly_chart(fig_b, use_container_width=True)