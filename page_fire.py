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

def render_fire():
    st.title("🔥 FIRE Retirement Advisor")
    st.markdown("---")

    user_id = st.session_state['user_id']

    # --- 1. Fetch Assets and Expenses from DB ---
    try:
        savings = db_manager.get_savings(user_id)
        user_ppf = db_manager.get_ppf_accounts(user_id)
        user_ssy = db_manager.get_ssy_accounts(user_id)
        user_fds = db_manager.get_fixed_deposits(user_id)
        home_assets = db_manager.get_home_assets(user_id)
        expenses = db_manager.get_expenses(user_id)
    except Exception as e:
        st.error(f"Error fetching data: {e}")
        return

    # Calculate current investment corpus
    exclude_cats = ('Public Provident Fund (PPF)', 'Sukanya Samriddhi Yojana (SSY)', 'Fixed/Recurring Deposit', 'Provident Fund (PF)')
    total_general_savings = sum(float(s['amount']) for s in savings if s['category'] not in exclude_cats)
    total_pf = sum(float(s['amount']) for s in savings if s['category'] == 'Provident Fund (PF)')
    total_ppf = sum(float(a['current_balance']) for a in user_ppf)
    total_ssy = sum(float(a['current_balance']) for a in user_ssy)
    total_fds = sum(float(fd['current_balance']) for fd in user_fds)

    total_assets_val = 0.0
    for asset in home_assets:
        price = float(asset['purchase_price'])
        rate = float(asset['depreciation_rate'])
        is_app = bool(asset.get('is_appreciating', False))
        override = asset.get('market_value_override')
        
        p_date = asset['purchase_date']
        if isinstance(p_date, str):
            p_date = datetime.strptime(p_date, "%Y-%m-%d").date()
            
        if override is not None:
            current_val = float(override)
        else:
            days_elapsed = (date.today() - p_date).days
            years_elapsed = max(0.0, days_elapsed / 365.25)
            if is_app:
                current_val = price * ((1.0 + rate / 100.0) ** years_elapsed)
            else:
                current_val = price * ((1.0 - rate / 100.0) ** years_elapsed)
        total_assets_val += current_val

    # Total liquid + long-term financial assets (excluding physical items like TVs/Furniture, but keeping Gold/Real Estate)
    financial_corpus = total_general_savings + total_pf + total_ppf + total_fds + total_ssy
    for asset in home_assets:
        if asset['category'] in ['Real Estate', 'Gold/Jewelry']:
            # Gold and Real Estate are financial retirement reserves
            p_price = float(asset['purchase_price'])
            rate = float(asset['depreciation_rate'])
            is_app = bool(asset.get('is_appreciating', False))
            override = asset.get('market_value_override')
            p_date = asset['purchase_date']
            if isinstance(p_date, str):
                p_date = datetime.strptime(p_date, "%Y-%m-%d").date()
            if override is not None:
                current_val = float(override)
            else:
                days_elapsed = (date.today() - p_date).days
                years_elapsed = max(0.0, days_elapsed / 365.25)
                if is_app:
                    current_val = p_price * ((1.0 + rate / 100.0) ** years_elapsed)
                else:
                    current_val = p_price * ((1.0 - rate / 100.0) ** years_elapsed)
            financial_corpus += current_val

    # Calculate average monthly expenses (last 90 days)
    today = date.today()
    past_90_days = today - timedelta(days=90)
    expenses_90d = [float(e['amount']) for e in expenses if e['expense_date'] >= past_90_days]
    
    # Average monthly expense (3 months)
    avg_monthly_expense = sum(expenses_90d) / 3.0 if expenses_90d else 40000.00
    
    # Average monthly savings
    savings_90d = [float(s['amount']) for s in savings if s['savings_date'] >= past_90_days]
    avg_monthly_savings = sum(savings_90d) / 3.0 if savings_90d else 15000.00

    # UI Inputs
    col_input, col_sim = st.columns([1.1, 2])

    with col_input:
        st.subheader("FIRE Calculator Inputs")
        
        current_age = st.slider("Current Age", min_value=18, max_value=70, value=30)
        retirement_age = st.slider("Target Retirement Age", min_value=current_age + 1, max_value=80, value=55)
        
        # Pre-filled values
        initial_net_worth = st.number_input(
            "Current Investment Corpus (₹)", 
            min_value=0.0, 
            value=max(1000.0, financial_corpus), 
            step=10000.0,
            help="Pre-loaded from savings, deposits, real estate, and gold."
        )
        
        monthly_savings = st.number_input(
            "Monthly Savings Rate (₹)", 
            min_value=0.0, 
            value=max(500.0, avg_monthly_savings), 
            step=1000.0,
            help="Your monthly contribution velocity to savings and investments."
        )

        monthly_expense_now = st.number_input(
            "Current Monthly Expenses (₹)", 
            min_value=1000.0, 
            value=max(1000.0, avg_monthly_expense), 
            step=1000.0,
            help="Average monthly expense baseline for inflation adjustments."
        )

        st.markdown("**Yield & Macro Assumptions**")
        inflation_rate = st.slider("Inflation Rate (% p.a.)", min_value=1.0, max_value=15.0, value=6.0, step=0.1)
        expected_return_pre = st.slider("Pre-Retirement Yield (% p.a.)", min_value=1.0, max_value=30.0, value=12.0, step=0.5)
        expected_return_post = st.slider("Post-Retirement Yield (% p.a.)", min_value=1.0, max_value=30.0, value=8.0, step=0.5)
        withdrawal_rate = st.slider("Safe Withdrawal Rate (%)", min_value=2.0, max_value=8.0, value=4.0, step=0.1)
        life_expectancy = st.slider("Life Expectancy (Years)", min_value=retirement_age + 1, max_value=100, value=85)

    with col_sim:
        st.subheader("🔥 Retirement Feasibility Analysis")
        
        fire_tabs = st.tabs(["📈 Deterministic Trend", "🎲 Monte Carlo Simulation"])
        
        # Math calculations (shared across tabs)
        years_to_retire = retirement_age - current_age
        months_to_retire = years_to_retire * 12
        
        # 1. Inflation adjusted expenses at retirement
        inflated_monthly_expense_ret = monthly_expense_now * ((1.0 + inflation_rate / 100.0) ** years_to_retire)
        annual_expense_ret = inflated_monthly_expense_ret * 12.0
        
        # 2. Target FIRE Corpus needed at retirement
        target_fire_corpus = annual_expense_ret / (withdrawal_rate / 100.0)
        
        # 3. Simulate accumulation month-by-month
        corpus = float(initial_net_worth)
        r_pre_monthly = (expected_return_pre / 100.0) / 12.0
        r_post_monthly = (expected_return_post / 100.0) / 12.0
        r_inflation_monthly = (inflation_rate / 100.0) / 12.0
        
        with fire_tabs[0]:
            ages_history = []
            corpus_history = []
            expenses_history = []
            
            # Month 0
            ages_history.append(current_age)
            corpus_history.append(corpus)
            expenses_history.append(monthly_expense_now)
            
            current_expense = monthly_expense_now
            
            # Accumulation Phase
            for m in range(1, months_to_retire + 1):
                corpus = corpus * (1 + r_pre_monthly) + float(monthly_savings)
                current_expense = current_expense * (1 + r_inflation_monthly)
                
                # Record yearly index
                if m % 12 == 0:
                    ages_history.append(current_age + (m // 12))
                    corpus_history.append(corpus)
                    expenses_history.append(current_expense)
                    
            actual_corpus_at_ret = corpus
            
            # Decumulation Phase (retirement onwards)
            retirement_years = life_expectancy - retirement_age
            retirement_months = retirement_years * 12
            
            for m in range(1, retirement_months + 1):
                # Apply interest first, then withdraw expense
                corpus = corpus * (1 + r_post_monthly) - (current_expense * (1 + r_inflation_monthly))
                corpus = max(0.00, corpus)
                current_expense = current_expense * (1 + r_inflation_monthly)
                
                if m % 12 == 0:
                    ages_history.append(retirement_age + (m // 12))
                    corpus_history.append(corpus)
                    expenses_history.append(current_expense)
                    
            final_corpus = corpus
            
            # Renders FIRE Target and Actual at retirement cards
            col_res1, col_res2 = st.columns(2)
            col_res1.metric("Target FIRE Corpus Needed", f"₹{target_fire_corpus:,.2f}", f"Expenses at Ret: ₹{annual_expense_ret:,.0f}/yr")
            col_res2.metric("Projected Corpus at Retirement", f"₹{actual_corpus_at_ret:,.2f}", f"Diff: ₹{actual_corpus_at_ret - target_fire_corpus:,.0f}")
            
            st.markdown("<br>", unsafe_allow_html=True)
            
            # Feasibility check
            if actual_corpus_at_ret >= target_fire_corpus:
                st.success(f"🎉 **On Track for FIRE:** Fantastic! Your projected corpus at age **{retirement_age}** exceeds your FIRE target by **₹{actual_corpus_at_ret - target_fire_corpus:,.2f}**. You will have enough to sustain your retirement.")
                if final_corpus > 0:
                    st.caption(f"💡 At age **{life_expectancy}**, your portfolio is projected to have a surplus of **₹{final_corpus:,.2f}** remaining.")
            else:
                deficit = target_fire_corpus - actual_corpus_at_ret
                n_months = months_to_retire
                if n_months > 0 and r_pre_monthly > 0:
                    factor = (((1 + r_pre_monthly) ** n_months) - 1) / r_pre_monthly
                    additional_savings_req = deficit / factor
                else:
                    additional_savings_req = 0.0
                    
                st.error(f"🚨 **FIRE Deficit:** Your projected corpus falls short of your target by **₹{deficit:,.2f}**.")
                st.markdown(f"""
                **To achieve your retirement target, choose one of these adjustments:**
                - Save an additional **₹{additional_savings_req:,.2f} / month** during your pre-retirement years.
                - Delay your retirement age by a few years to allow compounding more time.
                - Increase your pre-retirement portfolio yield (e.g. by allocating more to index/mutual funds).
                """)

            # Project Timeline chart
            st.markdown("<br>", unsafe_allow_html=True)
            st.subheader("📈 FIRE Portfolio Projection Timeline")
            
            df_fire = pd.DataFrame({
                "Age": ages_history,
                "Portfolio Value": corpus_history,
                "Yearly Expenses": [e * 12 for e in expenses_history]
            })
            
            fig = go.Figure()
            
            fig.add_trace(go.Scatter(
                x=df_fire["Age"],
                y=df_fire["Portfolio Value"],
                mode='lines',
                name='Projected Net Worth',
                line=dict(color='#6366F1', width=3),
                fill='tozeroy',
                fillcolor='rgba(99, 102, 241, 0.05)'
            ))
            
            fig.add_trace(go.Scatter(
                x=[retirement_age, retirement_age],
                y=[0, max(corpus_history) * 1.1],
                mode='lines',
                name='Retirement Age Trigger',
                line=dict(color='#F59E0B', width=2, dash='dash')
            ))
            
            fig.update_layout(
                title="FIRE Compounding Accumulation & Decumulation Phases",
                height=300,
                hovermode="x unified",
                xaxis_title="Age (Years)",
                yaxis_title="Portfolio Valuation (₹)",
                margin=dict(l=10, r=10, t=40, b=10)
            )
            st.plotly_chart(style_plotly_chart(fig), use_container_width=True)

        with fire_tabs[1]:
            st.markdown("#### Portfolio Survival Success Rate (Monte Carlo Model)")
            st.markdown("Runs **250 randomized yield and inflation paths** to determine the safety rate of your retirement plan under market volatility.")
            
            import numpy as np
            
            sims = 250
            n_years = life_expectancy - current_age
            n_months_total = n_years * 12
            
            pre_retire_months = (retirement_age - current_age) * 12
            
            # Annual standard deviations
            # Pre-retirement standard deviation = 6.0% (representing equity mix)
            # Post-retirement standard deviation = 4.0% (representing conservative mix)
            # Inflation standard deviation = 1.5%
            sd_pre_monthly = (6.0 / 100.0) / (12 ** 0.5)
            sd_post_monthly = (4.0 / 100.0) / (12 ** 0.5)
            sd_inf_monthly = (1.5 / 100.0) / (12 ** 0.5)
            
            pre_retire_mean = (expected_return_pre / 100.0) / 12.0
            post_retire_mean = (expected_return_post / 100.0) / 12.0
            inf_mean = (inflation_rate / 100.0) / 12.0
            
            sim_paths = []
            success_count = 0
            
            for sim in range(sims):
                path = []
                bal = float(initial_net_worth)
                path.append(bal)
                exp = monthly_expense_now
                
                failed = False
                for m in range(1, n_months_total + 1):
                    # Random monthly inflation
                    inf_rate_rand = np.random.normal(inf_mean, sd_inf_monthly)
                    exp = exp * (1 + inf_rate_rand)
                    
                    if m <= pre_retire_months:
                        ret_rate_rand = np.random.normal(pre_retire_mean, sd_pre_monthly)
                        bal = bal * (1 + ret_rate_rand) + float(monthly_savings)
                    else:
                        ret_rate_rand = np.random.normal(post_retire_mean, sd_post_monthly)
                        bal = bal * (1 + ret_rate_rand) - exp
                        
                    bal = max(0.00, bal)
                    if bal <= 0:
                        failed = True
                        
                    if m % 12 == 0:
                        path.append(bal)
                
                if not failed:
                    success_count += 1
                sim_paths.append(path)
                
            success_rate = (success_count / sims) * 100.0
            
            # Compute percentiles
            years_list = list(range(current_age, life_expectancy + 1))
            paths_arr = np.array(sim_paths)
            
            p10 = np.percentile(paths_arr, 10, axis=0)
            p50 = np.percentile(paths_arr, 50, axis=0)
            p90 = np.percentile(paths_arr, 90, axis=0)
            
            # Display Success Rate Card
            s_color = "#10B981" if success_rate >= 80 else ("#F59E0B" if success_rate >= 50 else "#EF4444")
            st.markdown(f"""
            <div style='background-color: rgba(23, 30, 46, 0.85); padding: 20px; border-radius: 12px; border: 1px solid rgba(255,255,255,0.05); text-align: center; margin-bottom: 20px;'>
                <span style='color: #9CA3AF; text-transform: uppercase; font-size: 0.85rem; font-weight: bold;'>Portfolio Survival Success Probability</span>
                <h1 style='color: {s_color}; font-size: 3rem; font-weight: 800; margin: 10px 0;'>{success_rate:.1f}%</h1>
                <span style='font-size: 0.95rem; color: #F3F4F6;'>Out of 250 simulated market outcomes, your portfolio survived in <strong>{success_count}</strong> paths.</span>
            </div>
            """, unsafe_allow_html=True)
            
            # Plotly percentile paths chart
            fig_mc = go.Figure()
            
            fig_mc.add_trace(go.Scatter(
                x=years_list, y=p90,
                mode='lines', name='Optimistic (90th Percentile)',
                line=dict(color='#10B981', width=2, dash='dash')
            ))
            fig_mc.add_trace(go.Scatter(
                x=years_list, y=p50,
                mode='lines', name='Median Track (50th Percentile)',
                line=dict(color='#6366F1', width=3),
                fill='tozeroy', fillcolor='rgba(99, 102, 241, 0.03)'
            ))
            fig_mc.add_trace(go.Scatter(
                x=years_list, y=p10,
                mode='lines', name='Pessimistic (10th Percentile)',
                line=dict(color='#EF4444', width=2, dash='dash')
            ))
            
            fig_mc.update_layout(
                title="Monte Carlo Portfolio Percentile Trajectories",
                height=300,
                hovermode="x unified",
                xaxis_title="Age (Years)",
                yaxis_title="Portfolio Value (₹)",
                margin=dict(l=10, r=10, t=40, b=10)
            )
            st.plotly_chart(style_plotly_chart(fig_mc), use_container_width=True)

    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown("""
    <div style="background-color: rgba(99, 102, 241, 0.06); border: 1px solid rgba(99, 102, 241, 0.15); border-radius: 8px; padding: 15px; font-size: 0.85rem; color: #9CA3AF;">
        💡 <strong>FIRE Philosophy:</strong> Reaching financial independence means you no longer work for money; your money works for you. By limiting your expenses post-retirement and maximizing yields pre-retirement, you can dramatically accelerate your timeline.
    </div>
    """, unsafe_allow_html=True)
