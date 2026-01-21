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

def calculate_annual_returns(daily_returns):
    """Calculates Calendar Year Returns from Daily Returns"""
    yearly = (1 + daily_returns).resample('Y').prod() - 1
    return yearly * 100

# -----------------------------------------------------------------------------
# DATA CLEANING & FETCHING
# -----------------------------------------------------------------------------

def clean_outliers(series):
    """
    Robust Cleaning using Rolling Median.
    Removes data spikes/drops that deviate significantly from the 5-day trend.
    """
    series = series.copy()
    
    # 1. Remove near-zero artifacts
    series[series <= 0.1] = np.nan 
    series = series.ffill()

    # 2. Rolling Median Filter
    rolling_med = series.rolling(window=5, center=True).median()
    rolling_med = rolling_med.fillna(method='bfill').fillna(method='ffill')
    
    # Threshold: < 50% or > 200% of median is a glitch
    is_bad = (series < 0.5 * rolling_med) | (series > 2.0 * rolling_med)
    
    if is_bad.any():
        series.loc[is_bad] = np.nan
        series = series.ffill()
        
    return series

def get_data(symbol, force_update=False):
    # Sanitize symbol for filename
    safe_sym = symbol.replace('^', '').replace('=', '').replace(':', '').split(' ')[0]
    path = os.path.join(DATA_FOLDER, f"{safe_sym}.csv")
    
    series = pd.Series(dtype=float)
    need_download = True

    # 1. Try Loading Local
    if os.path.exists(path) and not force_update:
        try:
            df = pd.read_csv(path, index_col=0, parse_dates=True)
            if not df.empty and 'Close' in df.columns:
                last_date = df.index[-1].date()
                if (date.today() - last_date).days > 3:
                    need_download = True
                else:
                    series = df['Close']
                    need_download = False
        except: 
            need_download = True

    # 2. Download from Yahoo
    if need_download:
        try:
            data = yf.download(symbol, period="max", progress=False, auto_adjust=True)
            if not data.empty:
                target_col = None
                if isinstance(data.columns, pd.MultiIndex):
                    if 'Close' in data.columns.get_level_values(0):
                        target_col = data['Close']
                        if isinstance(target_col, pd.DataFrame): target_col = target_col.iloc[:, 0]
                    elif 'Close' in data.columns.get_level_values(1):
                         data.columns = data.columns.droplevel(0)
                         if 'Close' in data.columns: target_col = data['Close']
                else:
                    if 'Close' in data.columns: target_col = data['Close']
                    elif 'Adj Close' in data.columns: target_col = data['Adj Close']
                
                if target_col is not None:
                    series = target_col
                    series.to_frame(name='Close').to_csv(path)
        except Exception as e:
            print(f"Error downloading {symbol}: {e}")
            return pd.Series(dtype=float)
            
    if series.empty: return series

    # 3. Clean Data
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

if 'flash_msg' in st.session_state:
    st.sidebar.success(st.session_state['flash_msg'])
    del st.session_state['flash_msg']

if st.sidebar.button("Force Reload All Data"): st.session_state['force'] = True
else: st.session_state['force'] = False

# --- DYNAMIC TICKER LOGIC ---
if 'custom_tickers' not in st.session_state:
    st.session_state['custom_tickers'] = {}

with st.sidebar.expander("➕ Add Custom Asset"):
    st.caption("E.g. Name: TCS, Symbol: TCS.NS")
    c_name = st.text_input("Asset Name", key="c_name_in")
    c_sym = st.text_input("Yahoo Symbol", key="c_sym_in")
    
    col_add, col_clear = st.columns(2)
    if col_add.button("Add Asset"):
        if c_name and c_sym:
            st.session_state['custom_tickers'][c_name] = c_sym.upper().strip()
            st.session_state['flash_msg'] = f"✅ Added: {c_name}"
            st.rerun() 
        else:
            st.error("Name and Symbol required")
            
    if col_clear.button("Clear Custom"):
        st.session_state['custom_tickers'] = {}
        st.session_state['flash_msg'] = "Custom assets cleared."
        st.rerun()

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
    # Fetch Data
    raw_df = fetch_aligned_data(ALL_TICKERS, selected, st.session_state['force'])
    
    if raw_df.empty: st.error("No data fetched."); st.stop()

    missing_assets = [t for t in selected if t not in raw_df.columns]
    if missing_assets:
        st.error(f"❌ Missing data for: {', '.join(missing_assets)}")
        st.stop()

    if benchmark_name not in raw_df.columns:
        st.error(f"❌ Benchmark '{benchmark_name}' data missing.")
        st.stop()
        
    df_clean = raw_df.dropna()
    if df_clean.empty: 
        st.error("No overlapping historical data found.")
        st.stop()

    # Calculate Returns (Full History)
    daily_rets_full = df_clean.pct_change().dropna()
    port_ret_full = (daily_rets_full * [weights[c] for c in df_clean.columns]).sum(axis=1)
    port_idx_full = (1 + port_ret_full).cumprod() * 100

    # Slice for Display
    mask_disp = daily_rets_full.index.date >= start_d
    if not any(mask_disp): st.error("Start date is after available data."); st.stop()

    ret_disp = daily_rets_full.loc[mask_disp]
    port_ret_disp = port_ret_full.loc[mask_disp]
    price_disp = df_clean.loc[df_clean.index.date >= start_d]

    # --- SIP CALCULATION ---
    sip_df = price_disp.resample('M').last()
    
    log = []
    cfs = [] 
    dates = []
    invested = 0.0
    
    units_port = {t:0.0 for t in df_clean.columns}
    units_bench = 0.0
    
    current_monthly_sip = sip_amt_initial
    
    for month_idx, (d, row) in enumerate(sip_df.iterrows()):
        
        if enable_step_up and month_idx > 0 and month_idx % 12 == 0:
            current_monthly_sip = current_monthly_sip * (1 + step_up_pct/100)
            
        inv_port, val_port = 0, 0
        
        # Portfolio
        for t in df_clean.columns:
            p = row[t]
            if pd.notna(p) and p > 0:
                amt = current_monthly_sip * weights[t]
                units_port[t] += amt/p
                inv_port += amt
                val_port += units_port[t]*p
        
        # Benchmark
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
    
    # XIRR
    xirr_port, xirr_bench = 0, 0
    if not res.empty and len(res) > 1:
        cfs_port = cfs.copy(); cfs_port[-1] += res['Port_Value'].iloc[-1]
        xirr_port = xirr(np.array(cfs_port), dates)
        
        cfs_bench = cfs.copy(); cfs_bench[-1] += res['Bench_Value'].iloc[-1]
        xirr_bench = xirr(np.array(cfs_bench), dates)

    # Risk Metrics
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
        
        asset_rets = daily_rets_full.loc[mask_disp]
        corr_matrix = asset_rets.corr()
    else:
        upside, downside, sharpe, max_dd_port, max_dd_bench = 0,0,0,0,0
        dd_port = pd.Series()
        corr_matrix = pd.DataFrame()

    # Rolling
    roll_full = calculate_rolling_returns(port_idx_full, [3,5,10])
    roll_disp = roll_full[roll_full.index.date >= start_d]
    
    bench_ret_full = daily_rets_full[benchmark_name]
    bench_idx_full = (1 + bench_ret_full).cumprod() * 100
    bench_roll_full = calculate_rolling_returns(bench_idx_full, [3,5,10])
    bench_roll_disp = bench_roll_full[bench_roll_full.index.date >= start_d]

    # Annual Returns Calculation
    port_annual = calculate_annual_returns(port_ret_disp)
    bench_annual = calculate_annual_returns(bench_ret_disp)
    
    # Combine for Plotting
    df_port_ann = pd.DataFrame({'Year': port_annual.index.year, 'Return': port_annual.values, 'Type': 'Portfolio'})
    df_bench_ann = pd.DataFrame({'Year': bench_annual.index.year, 'Return': bench_annual.values, 'Type': f'Benchmark ({benchmark_name})'})
    annual_combined = pd.concat([df_port_ann, df_bench_ann])

    # Calculate Win/Loss Count
    wins = 0
    losses = 0
    common_years = port_annual.index.intersection(bench_annual.index)
    for y in common_years:
        if port_annual.loc[y] > bench_annual.loc[y]:
            wins += 1
        else:
            losses += 1

    # --- DISPLAY ---
    t1, t2, t3, t4 = st.tabs(["💰 Wealth & SIP", "📅 Yearly Returns", "📊 Correlation & Risk", "📉 Rolling Analysis"])
    
    with t1:
        c1, c2, c3, c4 = st.columns(4)
        
        # Specific User Request for Delta String
        raw_diff = xirr_port - xirr_bench
        diff_str = f"{abs(raw_diff)*100:.2f}%"
        
        if raw_diff >= 0:
            delta_msg = f"Outperforms Benchmark by {diff_str}"
        else:
            delta_msg = f"Underperforms Benchmark by {diff_str}"
            
        c1.metric("Total Invested", f"₹{invested:,.0f}")
        c2.metric("Portfolio Value", f"₹{res['Port_Value'].iloc[-1]:,.0f}" if not res.empty else "0")
        # Attaching delta to Portfolio XIRR
        c3.metric("Portfolio XIRR", f"{xirr_port*100:.2f}%", delta=delta_msg)
        c4.metric("Benchmark XIRR", f"{xirr_bench*100:.2f}%")
        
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
        st.subheader("Calendar Year Performance")
        
        # Win/Loss Scorecard
        col_w, col_l = st.columns(2)
        col_w.metric("Years Portfolio Won", f"{wins} / {len(common_years)}")
        col_l.metric("Years Benchmark Won", f"{losses} / {len(common_years)}")
        
        st.write("---")
        
        if not annual_combined.empty:
            fig_yr = px.bar(
                annual_combined, 
                x='Year', 
                y='Return', 
                color='Type', 
                barmode='group',
                text='Return',
                color_discrete_map={'Portfolio': 'green', f'Benchmark ({benchmark_name})': 'gray'}
            )
            fig_yr.update_traces(texttemplate='%{text:.1f}%', textposition='outside')
            fig_yr.update_layout(xaxis_title="Year", yaxis_title="Return (%)")
            st.plotly_chart(fig_yr, use_container_width=True)
        else:
            st.warning("Not enough data for annual returns.")

    with t3:
        st.subheader("Asset Correlation Matrix")
        st.caption("How much assets move together. 1.0 = Lockstep, 0 = No Relation.")
        if not corr_matrix.empty:
            fig_corr = px.imshow(corr_matrix, text_auto=".2f", aspect="auto", color_continuous_scale="RdBu_r")
            st.plotly_chart(fig_corr, use_container_width=True)
        
        st.write("---")
        st.subheader("Risk Metrics")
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

    with t4:
        st.subheader("Portfolio Rolling CAGR (Averages)")
        
        avg_3y = roll_disp['3 Year'].mean()
        avg_5y = roll_disp['5 Year'].mean()
        avg_10y = roll_disp['10 Year'].mean()
        
        cm1, cm2, cm3 = st.columns(3)
        cm1.metric("Avg 3-Year Return", f"{avg_3y:.2f}%" if pd.notna(avg_3y) else "N/A")
        cm2.metric("Avg 5-Year Return", f"{avg_5y:.2f}%" if pd.notna(avg_5y) else "N/A")
        cm3.metric("Avg 10-Year Return", f"{avg_10y:.2f}%" if pd.notna(avg_10y) else "N/A")
        
        if roll_disp.dropna(how='all').empty: st.warning("Insufficient data.")
        else:
            fig = px.line(roll_disp, title="Portfolio Rolling Returns Trend", labels={'value':'CAGR %'})
            fig.add_hline(y=0, line_color='red')
            st.plotly_chart(fig, use_container_width=True)

        st.write("---")
        st.subheader(f"Benchmark Rolling CAGR ({benchmark_name})")
        if bench_roll_disp.dropna(how='all').empty: st.warning("Insufficient data.")
        else:
            fig_b = px.line(bench_roll_disp, title=f"Benchmark Rolling Returns: {benchmark_name}", labels={'value':'CAGR %'})
            fig_b.add_hline(y=0, line_color='red')
            st.plotly_chart(fig_b, use_container_width=True)