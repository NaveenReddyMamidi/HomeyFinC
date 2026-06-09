import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from datetime import datetime, date, timedelta
import db_manager

def style_plotly_chart(fig):
    """Applies premium dark-mode styling to Plotly figures."""
    fig.update_layout(
        paper_bgcolor='rgba(0,0,0,0)',
        plot_bgcolor='rgba(0,0,0,0)',
        font=dict(color='#F3F4F6', family='Outfit, sans-serif'),
        xaxis=dict(
            gridcolor='rgba(255, 255, 255, 0.05)',
            showgrid=True,
            zeroline=False
        ),
        yaxis=dict(
            gridcolor='rgba(255, 255, 255, 0.05)',
            showgrid=True,
            zeroline=False
        ),
        legend=dict(
            bgcolor='rgba(0,0,0,0)',
            font=dict(color='#F3F4F6')
        )
    )
    return fig

def render_suggestions():
    st.title("🎯 Investment Suggestions & Returns Simulator")
    st.markdown("---")

    user_id = st.session_state['user_id']

    # --- SECTION 1: LIQUID SAVINGS ANALYTICS ---
    try:
        savings = db_manager.get_savings(user_id)
        user_ppf = db_manager.get_ppf_accounts(user_id)
        user_ssy = db_manager.get_ssy_accounts(user_id)
        user_fds = db_manager.get_fixed_deposits(user_id)
    except Exception as e:
        st.error(f"Error fetching savings data: {e}")
        return

    exclude_cats = ('Public Provident Fund (PPF)', 'Sukanya Samriddhi Yojana (SSY)', 'Fixed/Recurring Deposit', 'Provident Fund (PF)')
    total_liquid_savings = sum(float(s['amount']) for s in savings if s['category'] not in exclude_cats)
    total_savings_overall = sum(float(s['amount']) for s in savings)
    total_locked_in = total_savings_overall - total_liquid_savings

    col_meta1, col_meta2 = st.columns([2, 1])

    with col_meta1:
        st.subheader("💡 Portfolio Liquidity Insights")
        st.markdown(f"""
        Your overall savings profile has been analyzed:
        - **Liquid Capital** represents money stored in normal savings accounts, stocks, mutual funds, or cash, which can be easily re-allocated.
        - **Locked-in Capital** represents investments in long-term tools like SSY, PPF, PF, or FDs.
        """)
        
    with col_meta2:
        st.markdown("""<div style='height: 10px;'></div>""", unsafe_allow_html=True)
        st.metric(
            label="Liquid Savings (Available to Invest)",
            value=f"₹{total_liquid_savings:,.2f}",
            delta=f"Total Assets Ledger: ₹{total_savings_overall:,.2f}"
        )

    st.markdown("<br>", unsafe_allow_html=True)

    # --- SECTION 2: RISK COMPASS / INVESTMENT TIER SUGGESTIONS ---
    st.subheader("🚦 Personalized Investment Recommendations")
    st.markdown("Select a risk appetite category to view matching investment vehicles, estimated yields, and strategies.")

    tab_low, tab_med, tab_high = st.tabs([
        "🛡️ Conservative (Low Risk)", 
        "📈 Moderate (Medium Risk)", 
        "🚀 Aggressive (High Risk)"
    ])

    with tab_low:
        st.markdown("""
        <div style="background: rgba(16, 185, 129, 0.05); border: 1px solid rgba(16, 185, 129, 0.2); border-radius: 12px; padding: 20px; margin-bottom: 20px;">
            <h4 style="color: #10B981; margin-top: 0px; font-weight: 700;">Conservative Profile (Low Volatility)</h4>
            <p style="color: #9CA3AF; font-size: 0.95rem;">Focuses on capital preservation, guaranteed interest rates, and tax exemptions. Best suited for short-to-medium-term goals or secure long-term retirement capital.</p>
        </div>
        """, unsafe_allow_html=True)

        col_l1, col_l2 = st.columns(2)
        with col_l1:
            st.markdown("""
            **Recommended Avenues:**
            1. **Public Provident Fund (PPF)**:
               - *Yield*: **7.1% p.a.** (Compounded annually)
               - *Lock-in*: 15 Years
               - *Tax*: EEE status (exempt from tax at all stages).
            2. **Fixed Deposits (FDs)**:
               - *Yield*: **6.5% - 7.5% p.a.** (Compounded quarterly)
               - *Lock-in*: Flexible (7 days to 10 years).
               - *Tax*: Interest taxed according to income slab.
            """)
        with col_l2:
            st.markdown("""
            3. **Sukanya Samriddhi Yojana (SSY)**:
               - *Yield*: **8.2% p.a.** (Compounded annually)
               - *Lock-in*: Til girl child turns 21.
               - *Eligibility*: Girl child under 10 years old.
            4. **Sovereign Gold Bonds (SGB)**:
               - *Yield*: **2.5% fixed interest p.a.** + gold market appreciation.
               - *Lock-in*: 8 Years (premature exit after 5 years).
            """)

    with tab_med:
        st.markdown("""
        <div style="background: rgba(245, 158, 11, 0.05); border: 1px solid rgba(245, 158, 11, 0.2); border-radius: 12px; padding: 20px; margin-bottom: 20px;">
            <h4 style="color: #F59E0B; margin-top: 0px; font-weight: 700;">Moderate Profile (Balanced Risk)</h4>
            <p style="color: #9CA3AF; font-size: 0.95rem;">Aims to beat inflation and achieve healthy capital appreciation by compounding broad-market stock portfolios with lower overall drawdown risk.</p>
        </div>
        """, unsafe_allow_html=True)

        col_m1, col_m2 = st.columns(2)
        with col_m1:
            st.markdown("""
            **Recommended Avenues:**
            1. **Nifty 50 Index Funds**:
               - *Yield*: **11.0% - 13.0% p.a.** (Historical average)
               - *Lock-in*: None (highly liquid).
               - *Strategy*: Tracks top 50 blue-chip companies in India. Low expense ratio.
            2. **Large-Cap Mutual Funds**:
               - *Yield*: **11.5% - 14.0% p.a.**
               - *Lock-in*: None (highly liquid).
               - *Focus*: Actively managed funds investing in market leaders.
            """)
        with col_m2:
            st.markdown("""
            3. **Balanced Advantage / Hybrid Funds**:
               - *Yield*: **9.5% - 11.5% p.a.**
               - *Lock-in*: None.
               - *Strategy*: Dynamically shifts allocations between equity and debt based on market valuations.
            4. **Corporate Bonds / Debt Funds**:
               - *Yield*: **8.0% - 9.5% p.a.**
               - *Lock-in*: None to low.
               - *Safety*: Lower volatility than equity, higher yields than standard bank deposits.
            """)

    with tab_high:
        st.markdown("""
        <div style="background: rgba(99, 102, 241, 0.05); border: 1px solid rgba(99, 102, 241, 0.2); border-radius: 12px; padding: 20px; margin-bottom: 20px;">
            <h4 style="color: #6366F1; margin-top: 0px; font-weight: 700;">Aggressive Profile (High Volatility)</h4>
            <p style="color: #9CA3AF; font-size: 0.95rem;">Maximizes long-term returns by targeting rapid-growth industries, mid-cap companies, and volatile asset classes. Requires an investment horizon of 5+ years.</p>
        </div>
        """, unsafe_allow_html=True)

        col_h1, col_h2 = st.columns(2)
        with col_h1:
            st.markdown("""
            **Recommended Avenues:**
            1. **Mid-Cap & Small-Cap Mutual Funds**:
               - *Yield*: **14.0% - 18.0%+ p.a.** (Historical long-term average)
               - *Lock-in*: None.
               - *Pros/Cons*: Massive growth potential but prone to severe short-term corrections.
            2. **Direct Equity Portfolio**:
               - *Yield*: Market-dependent (**Variable**)
               - *Lock-in*: None.
               - *Approach*: Value investing or growth stock selection. Best managed via research models.
            """)
        with col_h2:
            st.markdown("""
            3. **Sectoral / Thematic Mutual Funds**:
               - *Yield*: **15.0% - 20.0%+ p.a.** during cycles.
               - *Lock-in*: None.
               - *Focus*: Focuses on specific sectors (e.g. IT, Healthcare, Infrastructure, Banking).
            4. **Alternative Assets (Gold, Crypto)**:
               - *Yield*: Gold (**7.0% - 9.0%**), Crypto (**Highly Volatile**)
               - *Lock-in*: None.
               - *Role*: Gold acts as a hedge against inflation; Crypto is speculative.
            """)

    st.markdown("<br><hr>", unsafe_allow_html=True)

    # --- SECTION 3: RETURN SIMULATOR ---
    st.subheader("🔮 Expected Returns compounding Simulator")
    st.markdown("Simulate compound interest returns on your savings. Choose standard rates based on the profiles above or set a custom rate.")

    sim_col1, sim_col2 = st.columns([1.1, 2])

    with sim_col1:
        st.markdown("**Simulation Parameters**")
        
        # Preset buttons for expected returns
        rate_preset = st.radio(
            "Select Risk Preset (Pre-fills Yield)",
            ["Conservative (7.5%)", "Moderate (11.0%)", "Aggressive (15.0%)", "Custom Rate"],
            index=1
        )
        
        # Pre-fill yield slider based on selected preset
        default_yield = 11.0
        if rate_preset == "Conservative (7.5%)":
            default_yield = 7.5
        elif rate_preset == "Moderate (11.0%)":
            default_yield = 11.0
        elif rate_preset == "Aggressive (15.0%)":
            default_yield = 15.0
            
        # Capital principal inputs
        capital_principal = st.number_input(
            "Initial Principal Lumpsum (₹)", 
            min_value=0.0, 
            value=max(1000.0, total_liquid_savings), 
            step=5000.0,
            help="Defaulted to your total liquid savings balance, but customizable."
        )
        
        monthly_addition = st.number_input(
            "Ongoing Monthly Investment (₹) (Optional)", 
            min_value=0.0, 
            value=0.0, 
            step=500.0,
            help="Simulate adding regular monthly contributions (e.g., SIP) alongside your lumpsum principal."
        )

        expected_rate = st.slider(
            "Expected Annual Return (%)", 
            min_value=1.0, 
            max_value=30.0, 
            value=default_yield if rate_preset != "Custom Rate" else 12.0, 
            step=0.1,
            format="%.1f%%"
        )
        
        timeline_years = st.slider(
            "Investment Horizon (Years)", 
            min_value=1, 
            max_value=25, 
            value=10, 
            step=1
        )

    with sim_col2:
        # Perform compounding monthly simulation
        # Formula: month by month loop to capture continuous additions and compounding
        months_total = timeline_years * 12
        r_monthly = (expected_rate / 100.0) / 12.0
        
        current_balance = float(capital_principal)
        total_invested_acc = float(capital_principal)
        
        dates_list = []
        balances_list = []
        invested_list = []
        
        today_date = date.today()
        
        # Month 0 (initial)
        dates_list.append(today_date)
        balances_list.append(current_balance)
        invested_list.append(total_invested_acc)
        
        for m in range(1, months_total + 1):
            # Apply interest first, then add monthly deposit
            current_balance = current_balance * (1 + r_monthly) + float(monthly_addition)
            total_invested_acc += float(monthly_addition)
            
            # Approximate date
            approx_date = today_date + timedelta(days=m * 30.4375)
            
            dates_list.append(approx_date)
            balances_list.append(current_balance)
            invested_list.append(total_invested_acc)
            
        df_sim = pd.DataFrame({
            "Date": dates_list,
            "Total Value": balances_list,
            "Total Invested": invested_list
        })
        
        final_value = df_sim["Total Value"].iloc[-1]
        total_invested = df_sim["Total Invested"].iloc[-1]
        wealth_gained = max(0.00, final_value - total_invested)
        yield_ratio = (wealth_gained / total_invested * 100.0) if total_invested > 0 else 0.0
        
        # Display KPI cards
        k_col1, k_col2, k_col3 = st.columns(3)
        k_col1.metric("Final Portfolio Value", f"₹{final_value:,.2f}")
        k_col2.metric("Total Invested Amount", f"₹{total_invested:,.2f}")
        k_col3.metric("Wealth Gained (Interest)", f"₹{wealth_gained:,.2f}", delta=f"{yield_ratio:.1f}% Profit")
        
        # Render Plotly compounding timeline
        fig_sim = go.Figure()
        
        fig_sim.add_trace(go.Scatter(
            x=df_sim["Date"], 
            y=df_sim["Total Value"],
            mode='lines', 
            name='Projected Portfolio Value',
            line=dict(color='#10B981', width=3),
            fill='tozeroy', 
            fillcolor='rgba(16, 185, 129, 0.08)'
        ))
        
        fig_sim.add_trace(go.Scatter(
            x=df_sim["Date"], 
            y=df_sim["Total Invested"],
            mode='lines', 
            name='Capital Invested',
            line=dict(color='#6366F1', width=2, dash='dash')
        ))
        
        fig_sim.update_layout(
            title=f"Wealth Compounding Growth: ₹{final_value:,.2f} in {timeline_years} Years",
            height=300,
            hovermode="x unified",
            margin=dict(l=10, r=10, t=35, b=10)
        )
        
        st.plotly_chart(style_plotly_chart(fig_sim), use_container_width=True)

    st.markdown("<br><hr>", unsafe_allow_html=True)
    
    # Bottom Info Tips
    st.markdown("""
    <div style="background-color: rgba(99, 102, 241, 0.06); border: 1px solid rgba(99, 102, 241, 0.15); border-radius: 8px; padding: 15px; font-size: 0.85rem; color: #9CA3AF;">
        💡 <strong>Advisor Tip:</strong> Over long periods, even minor adjustments in annual return percentages (e.g., shifting from 11.0% moderate index funds to 14.5% aggressive mid-cap mutual funds) can result in exponentially higher wealth accumulation due to compounding loops. Always assess your risk tolerance before investing.
    </div>
    """, unsafe_allow_html=True)
