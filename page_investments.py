import streamlit as st
import pandas as pd
from datetime import datetime, date
import db_manager
import plotly.express as px
import plotly.graph_objects as go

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

def render_investments():
    st.title("💼 Investments & Deposits Portfolio")
    st.markdown("---")

    user_id = st.session_state['user_id']
    
    tab1, tab2, tab3 = st.tabs(["💸 Public Provident Fund (PPF)", "🏦 Fixed & Recurring Deposits", "📈 Mutual Fund SIP Planner"])

    # --- TAB 1: PPF TRACKER ---
    with tab1:
        st.subheader("Public Provident Fund (PPF)")
        st.markdown("""
        The **Public Provident Fund (PPF)** is one of India's most popular long-term savings schemes.
        - **Maturity**: 15 years (extendable in blocks of 5 years).
        - **Current Interest Rate**: **7.1% p.a.** (compounded annually).
        - **Tax Benefit**: Exempt-Exempt-Exempt (EEE) status under Section 80C.
        - **Limits**: Minimum ₹500, Maximum ₹1,50,000 per financial year.
        """)
        
        ppf_accounts = db_manager.get_ppf_accounts(user_id)
        
        ppf_col1, ppf_col2 = st.columns([1, 2])
        
        with ppf_col1:
            if not ppf_accounts:
                st.markdown("#### Open PPF Tracker")
                with st.form("ppf_setup_form"):
                    account_name = st.text_input("Account Label / Bank Name", placeholder="e.g. SBI PPF Account")
                    opening_date = st.date_input("Account Opening Date", value=date.today())
                    initial_bal = st.number_input("Current Balance (₹)", min_value=0.0, max_value=1500000.0, value=0.0, step=5000.0)
                    
                    submit_ppf = st.form_submit_button("Register PPF Account", type="primary")
                    if submit_ppf:
                        if len(account_name.strip()) > 0:
                            try:
                                db_manager.add_ppf_account(user_id, account_name, opening_date, initial_bal)
                                st.success(f"Registered PPF Account: {account_name}")
                                st.toast("PPF Account added!", icon="💸")
                                st.rerun()
                            except Exception as e:
                                st.error(str(e))
                        else:
                            st.error("Please enter a valid account name.")
            else:
                st.markdown("#### Record PPF Deposit")
                for ppf in ppf_accounts:
                    ppf_id = ppf['id']
                    name = ppf['account_name']
                    balance = float(ppf['current_balance'])
                    
                    with st.form(f"ppf_deposit_form_{ppf_id}"):
                        st.markdown(f"**Account**: {name} (Bal: ₹{balance:,.2f})")
                        deposit_amt = st.number_input("Deposit Amount (₹)", min_value=500.0, max_value=150000.0, value=1000.0, step=1000.0)
                        dep_date = st.date_input("Deposit Date", value=date.today())
                        submit_dep = st.form_submit_button("Record Deposit", type="primary")
                        
                        if submit_dep:
                            try:
                                db_manager.record_ppf_deposit(user_id, ppf_id, deposit_amt, dep_date)
                                st.success(f"Recorded ₹{deposit_amt:,.2f} deposit for {name}!")
                                st.toast("PPF Deposit recorded!", icon="💸")
                                st.rerun()
                            except Exception as e:
                                st.error(str(e))
                                
                    st.markdown("<div style='height: 15px;'></div>", unsafe_allow_html=True)
                    if st.button("Close PPF Account Record", key=f"del_ppf_{ppf_id}", type="secondary", use_container_width=True):
                        db_manager.delete_ppf_account(user_id, ppf_id)
                        st.toast("PPF Account deleted!", icon="🗑️")
                        st.rerun()

        with ppf_col2:
            if ppf_accounts:
                st.markdown("#### PPF Accounts Overview")
                for ppf in ppf_accounts:
                    name = ppf['account_name']
                    balance = float(ppf['current_balance'])
                    opening = ppf['opening_date']
                    if isinstance(opening, str):
                        opening = datetime.strptime(opening, "%Y-%m-%d").date()
                        
                    today_dt = date.today()
                    years_elapsed = (today_dt - opening).days / 365.25
                    years_left = max(0.0, 15.0 - years_elapsed)
                    
                    st.markdown(f"""
                    <div style='background-color: #171E2E; padding: 18px; border-radius: 10px; border: 1px solid rgba(99,102,241,0.15); margin-bottom: 20px;'>
                        <div style='display: flex; justify-content: space-between;'>
                            <strong style='font-size: 1.15rem; color: #F3F4F6;'>💸 {name}</strong>
                            <span style='color: #10B981; font-weight: bold;'>7.1% p.a.</span>
                        </div>
                        <div style='display: grid; grid-template-columns: repeat(3, 1fr); gap: 15px; margin-top: 15px; font-size: 0.9rem;'>
                            <div>
                                <span style='color: #9CA3AF;'>Current Balance</span><br>
                                <strong style='color: #F3F4F6; font-size: 1.05rem;'>₹{balance:,.2f}</strong>
                            </div>
                            <div>
                                <span style='color: #9CA3AF;'>Opening Date</span><br>
                                <strong style='color: #F3F4F6;'>{opening}</strong>
                            </div>
                            <div>
                                <span style='color: #9CA3AF;'>Maturity Remaining</span><br>
                                <strong style='color: #F59E0B;'>{years_left:.1f} Years</strong>
                            </div>
                        </div>
                    </div>
                    """, unsafe_allow_html=True)
                    
                    # Projections
                    st.markdown("##### 📈 15-Year Compound Growth projection")
                    sim_annual = st.slider("Simulated Annual Deposit (₹)", min_value=500, max_value=150000, value=50000, step=5000, key=f"sim_ppf_{ppf['id']}")
                    
                    r = 0.071
                    bal = balance
                    records = []
                    
                    elapsed = int(years_elapsed)
                    
                    for yr in range(1, 16):
                        yr_date = opening.year + yr
                        dep = sim_annual if yr <= 15 else 0.0
                        interest = (bal + dep) * r
                        bal = (bal + dep) * (1 + r)
                        
                        records.append({
                            "Year": yr,
                            "Calendar Year": yr_date,
                            "Deposit (₹)": dep,
                            "Interest Earned (₹)": interest,
                            "Projected Balance (₹)": bal
                        })
                        
                    df_proj = pd.DataFrame(records)
                    fig_ppf = px.area(
                        df_proj, x="Year", y="Projected Balance (₹)",
                        title=f"Projected Maturity Balance: ₹{bal:,.2f}",
                        color_discrete_sequence=["#10B981"]
                    )
                    st.plotly_chart(style_plotly_chart(fig_ppf), use_container_width=True)
            else:
                st.info("Setup a PPF account on the left to see compounding growth trends.")

    # --- TAB 2: FD & RD MANAGER ---
    with tab2:
        st.subheader("Fixed & Recurring Deposits")
        
        fds = db_manager.get_fixed_deposits(user_id)
        
        fd_col1, fd_col2 = st.columns([1, 2])
        
        with fd_col1:
            st.markdown("#### Add Deposit Account")
            with st.form("fd_setup_form", clear_on_submit=True):
                bank_name = st.text_input("Bank Name", placeholder="e.g. HDFC Bank")
                dep_type = st.selectbox("Deposit Type", ["Fixed Deposit (FD)", "Recurring Deposit (RD)"])
                principal = st.number_input("Principal Amount / Monthly Installment (₹)", min_value=500.0, step=5000.0, format="%.2f")
                interest_rate = st.number_input("Interest Rate (% p.a.)", min_value=1.0, max_value=15.0, value=7.0, step=0.1, format="%.2f")
                tenure = st.number_input("Tenure (Months)", min_value=1, max_value=120, value=12, step=1)
                opening_date = st.date_input("Opening Date", value=date.today())
                current_bal = st.number_input("Current Balance (₹) (Optional)", min_value=0.0, value=0.0, step=5000.0)
                
                submit_fd = st.form_submit_button("Record Deposit Account", type="primary")
                if submit_fd:
                    if len(bank_name.strip()) > 0 and principal > 0:
                        try:
                            # Default current balance
                            init_bal = current_bal if current_bal > 0 else None
                            db_manager.add_fixed_deposit(
                                user_id, bank_name, dep_type.split()[0], principal,
                                interest_rate, int(tenure), opening_date, init_bal
                            )
                            st.success(f"Registered {dep_type} at {bank_name}!")
                            st.toast("Deposit registered!", icon="🏦")
                            st.rerun()
                        except Exception as e:
                            st.error(str(e))
                    else:
                        st.error("Please enter a valid bank name and principal amount.")
                        
            # RD Deposit Form
            rds = [f for f in fds if f['deposit_type'] == 'RD']
            if rds:
                st.markdown("---")
                st.markdown("#### Record RD Monthly Installment")
                for rd in rds:
                    with st.form(f"rd_pay_form_{rd['id']}"):
                        st.markdown(f"**RD**: {rd['bank_name']} (Monthly Installment: ₹{float(rd['principal_amount']):,.0f})")
                        rd_amt = float(rd['principal_amount'])
                        rd_date = st.date_input("Payment Date", value=date.today(), key=f"rd_date_{rd['id']}")
                        submit_rd = st.form_submit_button("Record RD Deposit", type="primary")
                        
                        if submit_rd:
                            try:
                                db_manager.record_fd_rd_deposit(user_id, rd['id'], rd_amt, rd_date)
                                st.success(f"Recorded installment of ₹{rd_amt:,.2f} for {rd['bank_name']}!")
                                st.toast("RD Installment logged!", icon="🏦")
                                st.rerun()
                            except Exception as e:
                                st.error(str(e))

        with fd_col2:
            st.markdown("#### Active Deposits")
            if not fds:
                st.info("No active Fixed or Recurring Deposits found.")
            else:
                for idx, fd in enumerate(fds):
                    fd_id = fd['id']
                    name = fd['bank_name']
                    dtype = fd['deposit_type']
                    principal_val = float(fd['principal_amount'])
                    rate = float(fd['interest_rate'])
                    tenure_val = int(fd['tenure_months'])
                    opening = fd['opening_date']
                    balance = float(fd['current_balance'])
                    
                    if isinstance(opening, str):
                        opening = datetime.strptime(opening, "%Y-%m-%d").date()
                        
                    # Calculations for maturity
                    import calendar
                    
                    # Maturity date
                    months = tenure_val
                    month = opening.month - 1 + months
                    year = opening.year + month // 12
                    month = month % 12 + 1
                    day = min(opening.day, calendar.monthrange(year, month)[1])
                    maturity_date = date(year, month, day)
                    
                    today_dt = date.today()
                    days_remaining = (maturity_date - today_dt).days
                    
                    # Compute maturity value projection
                    if dtype == "FD":
                        # FD: Compounded quarterly by default in India: A = P(1 + r/4)^(4n)
                        n = tenure_val / 12.0
                        proj_maturity = principal_val * ((1 + (rate / 100.0) / 4) ** (4 * n))
                        total_contribution = principal_val
                    else:
                        # RD: Monthly deposits compounded quarterly
                        # Standard RD formula in India: M = P * ((1 + i)^n - 1) / (1 - (1 + i)^(-1/3))
                        # Or approximated via monthly calculations
                        i = (rate / 100.0) / 4.0
                        total_deposits = tenure_val
                        proj_maturity = 0.0
                        # Simple RD monthly compound calculation:
                        for m in range(total_deposits):
                            # Compound each monthly installment for remaining quarters
                            remaining_months = total_deposits - m
                            remaining_quarters = remaining_months / 3.0
                            proj_maturity += principal_val * ((1 + i) ** (4 * (remaining_quarters / 4)))
                        total_contribution = principal_val * total_deposits
                        
                    interest_earned = max(0.0, proj_maturity - total_contribution)
                    percent_matured = min(100.0, max(0.0, (1 - (days_remaining / (tenure_val * 30.4375))) * 100.0))
                    
                    status_tag = ""
                    if days_remaining <= 0:
                        status_tag = "<span style='color: #10B981; font-weight: bold;'>🎉 MATURED</span>"
                        percent_matured = 100.0
                    else:
                        status_tag = f"<span style='color: #9CA3AF;'>Matures in {days_remaining} days</span>"
                        
                    st.markdown(f"""
                    <div style='background-color: #171E2E; padding: 18px; border-radius: 10px; border: 1px solid rgba(255,255,255,0.05); margin-bottom: 15px;'>
                        <div style='display: flex; justify-content: space-between; align-items: center; border-bottom: 1px solid rgba(255,255,255,0.05); padding-bottom: 8px;'>
                            <strong style='font-size: 1.15rem; color: #F3F4F6;'>🏦 {name} ({dtype})</strong>
                            {status_tag}
                        </div>
                        <div style='display: grid; grid-template-columns: repeat(3, 1fr); gap: 15px; margin-top: 12px; font-size: 0.9rem;'>
                            <div>
                                <span style='color: #9CA3AF;'>{"Monthly Deposit" if dtype == "RD" else "Principal Amount"}</span><br>
                                <strong style='color: #F3F4F6;'>₹{principal_val:,.2f}</strong>
                            </div>
                            <div>
                                <span style='color: #9CA3AF;'>Current Balance</span><br>
                                <strong style='color: #10B981;'>₹{balance:,.2f}</strong>
                            </div>
                            <div>
                                <span style='color: #9CA3AF;'>Interest Rate</span><br>
                                <strong style='color: #F3F4F6;'>{rate:.2f}% p.a.</strong>
                            </div>
                            <div>
                                <span style='color: #9CA3AF;'>Opening Date</span><br>
                                <strong style='color: #F3F4F6;'>{opening}</strong>
                            </div>
                            <div>
                                <span style='color: #9CA3AF;'>Maturity Date</span><br>
                                <strong style='color: #F3F4F6;'>{maturity_date} ({tenure_val} Months)</strong>
                            </div>
                            <div>
                                <span style='color: #10B981;'>Est. Maturity Value</span><br>
                                <strong style='color: #10B981; font-size: 1.05rem;'>₹{proj_maturity:,.2f}</strong>
                            </div>
                        </div>
                    </div>
                    """, unsafe_allow_html=True)
                    st.progress(percent_matured / 100.0)
                    
                    # Actions layout
                    act_col1, act_col2 = st.columns([3, 1])
                    with act_col1:
                        st.caption(f"💡 **Contribution Summary**: Total deposits will sum to **₹{total_contribution:,.2f}**, generating **₹{interest_earned:,.2f}** in yield.")
                    with act_col2:
                        if st.button("Delete Deposit", key=f"del_fd_{fd_id}", use_container_width=True):
                            db_manager.delete_fixed_deposit(user_id, fd_id)
                            st.toast("Deposit record deleted!", icon="🗑️")
                            st.rerun()
                            
                    st.markdown("<br><hr>", unsafe_allow_html=True)

    # --- TAB 3: SIP WEALTH PLANNER ---
    with tab3:
        st.subheader("Mutual Fund SIP & Wealth Planner")
        st.markdown("""
        Project the compound growth of your **Systematic Investment Plan (SIP)** investments over long-term timelines.
        SIPs are ideal for compounding mutual fund holdings over time.
        """)
        
        sip_col1, sip_col2 = st.columns([1, 2])
        
        with sip_col1:
            st.markdown("#### Wealth Simulator Inputs")
            monthly_sip = st.number_input("Monthly SIP Amount (₹)", min_value=100.0, value=10000.0, step=1000.0)
            expected_returns = st.slider("Expected Annual Return (%)", min_value=1.0, max_value=30.0, value=12.0, step=0.5)
            duration_years = st.slider("Investment Period (Years)", min_value=1, max_value=40, value=10)
            
        with sip_col2:
            # SIP Compound Formula: M = P * [ ( (1 + i)^n - 1 ) / i ] * (1 + i)
            # where P is monthly deposit, i is monthly return rate, n is number of months
            P = monthly_sip
            i = (expected_returns / 100.0) / 12.0
            n = duration_years * 12
            
            total_invested = P * n
            future_value = P * ((( (1 + i)**n ) - 1) / i) * (1 + i)
            wealth_gained = max(0.0, future_value - total_invested)
            
            # Pie Chart
            pie_fig = go.Figure(data=[go.Pie(
                labels=['Invested Amount', 'Est. Wealth Gained'],
                values=[total_invested, wealth_gained],
                hole=.4,
                marker_colors=['#6366F1', '#10B981']
            )])
            pie_fig.update_layout(
                title=f"SIP Breakdown (Total: ₹{future_value:,.2f})",
                height=220,
                margin=dict(l=10, r=10, t=35, b=10),
                legend=dict(orientation="h", yanchor="bottom", y=-0.2, xanchor="center", x=0.5)
            )
            st.plotly_chart(style_plotly_chart(pie_fig), use_container_width=True)
            
            # Sub metrics
            m1, m2 = st.columns(2)
            m1.metric("Total Invested Amount", f"₹{total_invested:,.2f}")
            m2.metric("Estimated Wealth Gained", f"₹{wealth_gained:,.2f}", delta=f"+{wealth_gained/total_invested*100:.1f}% Yield Ratio")
            
            # Compound growth area chart
            growth_records = []
            current_bal = 0.0
            for yr in range(1, duration_years + 1):
                y_months = yr * 12
                y_invested = P * y_months
                y_val = P * ((( (1 + i)**y_months ) - 1) / i) * (1 + i)
                growth_records.append({
                    "Year": yr,
                    "Total Invested (₹)": y_invested,
                    "Total Portfolio Value (₹)": y_val
                })
            df_sip_growth = pd.DataFrame(growth_records)
            
            fig_sip_growth = go.Figure()
            fig_sip_growth.add_trace(go.Scatter(
                x=df_sip_growth['Year'], y=df_sip_growth['Total Portfolio Value (₹)'],
                mode='lines', name='Total Value',
                line=dict(color='#10B981', width=3),
                fill='tozeroy', fillcolor='rgba(16, 185, 129, 0.1)'
            ))
            fig_sip_growth.add_trace(go.Scatter(
                x=df_sip_growth['Year'], y=df_sip_growth['Total Invested (₹)'],
                mode='lines', name='Invested Amount',
                line=dict(color='#6366F1', width=2, dash='dash')
            ))
            fig_sip_growth.update_layout(
                title="Investment Growth Timeline",
                height=250,
                margin=dict(l=10, r=10, t=35, b=10)
            )
            st.plotly_chart(style_plotly_chart(fig_sip_growth), use_container_width=True)
