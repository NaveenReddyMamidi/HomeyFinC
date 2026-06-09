import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, date, timedelta
import db_manager
import ml_models
import populate_data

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

def calculate_wealth_score(user_id, expenses, savings, bills, goals, user_loans, user_cards, user_ppf, user_ssy, user_fds, home_assets, budgets, total_assets, total_liabilities):
    base_score = 300
    details = []
    today = date.today()

    # 1. Emergency Fund (Max 150)
    emergency_goals = [g for g in goals if "emergency" in g['goal_name'].lower()]
    ef_points = 0
    if emergency_goals:
        best_progress = 0.0
        for eg in emergency_goals:
            target = float(eg['target_amount'])
            current = float(eg['current_amount'])
            progress = (current / target) if target > 0 else 0.0
            if progress > best_progress:
                best_progress = progress
        if best_progress >= 0.8:
            ef_points = 150
            details.append(("🛡️ Emergency Fund Goal", "Progress >= 80% (+150 pts)"))
        elif best_progress >= 0.5:
            ef_points = 75
            details.append(("🛡️ Emergency Fund Goal", "Progress 50% - 80% (+75 pts)"))
        else:
            details.append(("🛡️ Emergency Fund Goal", "Progress < 50% (+0 pts)"))
    else:
        # Fallback to general savings vs expenses
        total_sav = sum(float(s['amount']) for s in savings)
        avg_monthly_exp = 30000.0
        if expenses:
            dates = []
            for e in expenses:
                d = e['expense_date']
                if isinstance(d, str):
                    d = datetime.strptime(d, "%Y-%m-%d").date()
                dates.append(d)
            if dates:
                span_days = max(1, (max(dates) - min(dates)).days)
                span_months = max(1.0, span_days / 30.4375)
                total_exp_all = sum(float(e['amount']) for e in expenses)
                avg_monthly_exp = total_exp_all / span_months

        if total_sav >= 3 * avg_monthly_exp:
            ef_points = 150
            details.append(("🛡️ Emergency Savings", "Savings >= 3x monthly expenses (+150 pts)"))
        elif total_sav >= 1.5 * avg_monthly_exp:
            ef_points = 75
            details.append(("🛡️ Emergency Savings", "Savings >= 1.5x monthly expenses (+75 pts)"))
        else:
            details.append(("🛡️ Emergency Savings", "Savings < 1.5x monthly expenses (+0 pts)"))

    # 2. Debt-to-Asset Ratio (Max 150)
    debt_points = 0
    if total_assets > 0:
        ratio = total_liabilities / total_assets
        if ratio < 0.10:
            debt_points = 150
            details.append(("📉 Debt-to-Asset Ratio", f"Low debt ratio: {ratio*100:.1f}% (+150 pts)"))
        elif ratio <= 0.30:
            debt_points = 100
            details.append(("📉 Debt-to-Asset Ratio", f"Moderate debt ratio: {ratio*100:.1f}% (+100 pts)"))
        elif ratio <= 0.50:
            debt_points = 50
            details.append(("📉 Debt-to-Asset Ratio", f"High debt ratio: {ratio*100:.1f}% (+50 pts)"))
        else:
            details.append(("📉 Debt-to-Asset Ratio", f"Critical debt ratio: {ratio*100:.1f}% (+0 pts)"))
    else:
        details.append(("📉 Debt-to-Asset Ratio", "No assets recorded (+0 pts)"))

    # 3. Wants Budget Discipline (Max 150)
    wants_points = 0
    wants_cats = {"Dining Out", "Entertainment", "Shopping", "Travel", "Gifts", "Miscellaneous", "Wants", "Leisure"}
    wants_limits = sum(float(b['monthly_limit']) for b in budgets if b['category'] in wants_cats)
    
    this_month_start = date(today.year, today.month, 1)
    wants_spent = 0.0
    total_spent_this_month = 0.0
    for e in expenses:
        e_date = e['expense_date']
        if isinstance(e_date, str):
            e_date = datetime.strptime(e_date, "%Y-%m-%d").date()
        if e_date >= this_month_start:
            total_spent_this_month += float(e['amount'])
            if e['category'] in wants_cats:
                wants_spent += float(e['amount'])

    if wants_limits > 0:
        if wants_spent <= wants_limits:
            wants_points = 150
            details.append(("🛍️ Wants Budget Discipline", "Wants spending within budget (+150 pts)"))
        else:
            details.append(("🛍️ Wants Budget Discipline", "Exceeded wants budget (+0 pts)"))
    else:
        if total_spent_this_month > 0:
            pct = wants_spent / total_spent_this_month
            if pct <= 0.30:
                wants_points = 150
                details.append(("🛍️ Wants Spending", f"Wants spending is {pct*100:.1f}% of total (<= 30%) (+150 pts)"))
            else:
                details.append(("🛍️ Wants Spending", f"Wants spending is {pct*100:.1f}% of total (> 30%) (+0 pts)"))
        else:
            wants_points = 150
            details.append(("🛍️ Wants Spending", "No expenses recorded this month (+150 pts)"))

    # 4. Overdue Bills (Max 150)
    overdue_count = 0
    for bill in bills:
        due = bill['due_date']
        if isinstance(due, str):
            due = datetime.strptime(due, "%Y-%m-%d").date()
        if bill['status'] == 'Pending' and due < today:
            overdue_count += 1
    
    bill_points = max(0, 150 - overdue_count * 50)
    if overdue_count == 0:
        details.append(("📅 Overdue Bills", "No overdue bills (+150 pts)"))
    else:
        details.append(("📅 Overdue Bills", f"{overdue_count} overdue bill(s) (+{bill_points} pts)"))

    # 5. Savings Rate (Max 150)
    monthly_sav = sum(float(s['amount']) for s in savings if s['savings_date'] >= this_month_start)
    monthly_exp = sum(float(e['amount']) for e in expenses if e['expense_date'] >= this_month_start)
    total_flow = monthly_sav + monthly_exp
    rate = (monthly_sav / total_flow * 100) if total_flow > 0 else 0.0
    
    sav_rate_points = 0
    if rate >= 30.0:
        sav_rate_points = 150
        details.append(("💰 Monthly Savings Rate", f"High: {rate:.1f}% (>= 30%) (+150 pts)"))
    elif rate >= 20.0:
        sav_rate_points = 100
        details.append(("💰 Monthly Savings Rate", f"Healthy: {rate:.1f}% (20%-30%) (+100 pts)"))
    elif rate >= 10.0:
        sav_rate_points = 50
        details.append(("💰 Monthly Savings Rate", f"Moderate: {rate:.1f}% (10%-20%) (+50 pts)"))
    else:
        details.append(("💰 Monthly Savings Rate", f"Low: {rate:.1f}% (< 10%) (+0 pts)"))

    # 6. Investment Diversification (Max 150)
    div_count = 0
    if user_ppf: div_count += 1
    if user_ssy: div_count += 1
    if user_fds: div_count += 1
    if home_assets: div_count += 1
    
    div_points = 0
    if div_count >= 2:
        div_points = 150
        details.append(("💎 Asset Diversification", f"{div_count} asset types held (+150 pts)"))
    elif div_count == 1:
        div_points = 75
        details.append(("💎 Asset Diversification", "1 asset type held (+75 pts)"))
    else:
        details.append(("💎 Asset Diversification", "No assets held (+0 pts)"))

    total_score = base_score + ef_points + debt_points + wants_points + bill_points + sav_rate_points + div_points
    return total_score, details

def draw_gauge_chart(score):
    if score < 500:
        color = "#EF4444"
        category = "Struggling"
    elif score < 650:
        color = "#F59E0B"
        category = "Stable"
    elif score < 780:
        color = "#10B981"
        category = "Healthy"
    else:
        color = "#8B5CF6"
        category = "Elite"
        
    fig = go.Figure(go.Indicator(
        mode = "gauge+number",
        value = score,
        domain = {'x': [0, 1], 'y': [0, 1]},
        title = {'text': f"Wealth Score: {category}", 'font': {'size': 18, 'color': '#F3F4F6'}},
        gauge = {
            'axis': {'range': [300, 900], 'tickwidth': 1, 'tickcolor': "#F3F4F6"},
            'bar': {'color': color},
            'bgcolor': "rgba(0,0,0,0)",
            'borderwidth': 2,
            'bordercolor': "rgba(255,255,255,0.1)",
            'steps': [
                {'range': [300, 500], 'color': 'rgba(239, 68, 68, 0.1)'},
                {'range': [500, 650], 'color': 'rgba(245, 158, 11, 0.1)'},
                {'range': [650, 780], 'color': 'rgba(16, 185, 129, 0.1)'},
                {'range': [780, 900], 'color': 'rgba(139, 92, 246, 0.1)'}
            ],
            'threshold': {
                'line': {'color': "white", 'width': 4},
                'thickness': 0.75,
                'value': score
            }
        }
    ))
    
    fig.update_layout(
        paper_bgcolor='rgba(0,0,0,0)',
        plot_bgcolor='rgba(0,0,0,0)',
        font={'color': "#F3F4F6", 'family': "Outfit, sans-serif"},
        height=220,
        margin=dict(l=20, r=20, t=40, b=20)
    )
    return fig

def render_dashboard():
    st.title("📈 Financial Analytics Dashboard")
    st.markdown("---")

    # Get logged in user ID
    user_id = st.session_state['user_id']

    # Fetch datasets
    try:
        expenses = db_manager.get_expenses(user_id)
        savings = db_manager.get_savings(user_id)
        bills = db_manager.get_bills(user_id)
        goals = db_manager.get_savings_goals(user_id)
        user_loans = db_manager.get_loans(user_id)
        user_cards = db_manager.get_credit_cards(user_id)
        user_insurances = db_manager.get_insurances(user_id)
        user_ppf = db_manager.get_ppf_accounts(user_id)
        user_fds = db_manager.get_fixed_deposits(user_id)
        user_ssy = db_manager.get_ssy_accounts(user_id)
        home_assets = db_manager.get_home_assets(user_id)
        budgets = db_manager.get_monthly_budgets(user_id)
    except Exception as e:
        st.error(f"Error fetching data: {e}")
        return

    # Database Empty State check
    if not expenses and not savings and not bills:
        st.info("👋 Welcome to HomeyFinC! The database is currently empty.")
        st.markdown("""
        To explore the visual analytics, ML projections, and notification systems immediately,
        you can seed the database with **90 days of realistic pre-populated transaction data** using the button below.
        Alternatively, use the navigation menu on the left to add your details manually.
        """)
        
        if st.button("🌱 Populate Database with Sample Data", type="primary"):
            with st.spinner("Generating realistic financial data..."):
                populate_data.populate_user_sample_data(user_id)
            st.success("Sample data seeded! Loading dashboard...")
            st.rerun()
        return

    # --- Actions & Alerts Notifications Center banner ---
    today = date.today()
    overdue_bills = []
    for bill in bills:
        due = bill['due_date']
        if isinstance(due, str):
            due = datetime.strptime(due, "%Y-%m-%d").date()
        if bill['status'] == 'Pending' and due < today:
            overdue_days = (today - due).days
            overdue_bills.append(f"⚠️ **{bill['bill_name']}** of **₹{float(bill['amount']):,.2f}** was due on {due} (Overdue by {overdue_days} days).")

    maturing_investments = []
    import calendar
    for fd in user_fds:
        opening = fd['opening_date']
        if isinstance(opening, str):
            opening = datetime.strptime(opening, "%Y-%m-%d").date()
        
        tenure_val = int(fd['tenure_months'])
        month = opening.month - 1 + tenure_val
        year = opening.year + month // 12
        month = month % 12 + 1
        day = min(opening.day, calendar.monthrange(year, month)[1])
        maturity_date = date(year, month, day)
        
        days_remaining = (maturity_date - today).days
        if 0 <= days_remaining <= 30:
            maturing_investments.append(f"🏦 **{fd['bank_name']} ({fd['deposit_type']})** of **₹{float(fd['principal_amount']):,.2f}** matures in **{days_remaining} days** (on {maturity_date}).")
        elif days_remaining < 0:
            maturing_investments.append(f"🎉 **{fd['bank_name']} ({fd['deposit_type']})** has **MATURED** on {maturity_date}! Current Balance: ₹{float(fd['current_balance']):,.2f}.")

    for p in user_ppf:
        opening = p['opening_date']
        if isinstance(opening, str):
            opening = datetime.strptime(opening, "%Y-%m-%d").date()
        years_elapsed = (today - opening).days / 365.25
        years_remaining = 15.0 - years_elapsed
        if years_remaining <= 0.5 and years_remaining > 0:
            maturing_investments.append(f"💸 **PPF Account '{p['account_name']}'** matures in **{years_remaining*12:.1f} months** (15-year maturity).")
        elif years_remaining <= 0:
            maturing_investments.append(f"🎉 **PPF Account '{p['account_name']}'** has matured (15-year period completed).")

    for s in user_ssy:
        opening = s['opening_date']
        if isinstance(opening, str):
            opening = datetime.strptime(opening, "%Y-%m-%d").date()
        years_elapsed = (today - opening).days / 365.25
        years_remaining = 21.0 - years_elapsed
        if years_remaining <= 0.5 and years_remaining > 0:
            maturing_investments.append(f"👧 **SSY Account '{s['child_name']}'** matures in **{years_remaining*12:.1f} months** (21-year maturity).")
        elif years_remaining <= 0:
            maturing_investments.append(f"🎉 **SSY Account '{s['child_name']}'** has matured (21-year period completed).")

    this_month_start = date(today.year, today.month, 1)
    elapsed_days = max(1, today.day)
    total_days_in_month = calendar.monthrange(today.year, today.month)[1]
    
    actual_spent = {}
    for exp in expenses:
        exp_date = exp['expense_date']
        if isinstance(exp_date, str):
            exp_date = datetime.strptime(exp_date, "%Y-%m-%d").date()
        if exp_date >= this_month_start:
            cat = exp['category']
            actual_spent[cat] = actual_spent.get(cat, 0.0) + float(exp['amount'])
            
    budget_warnings = []
    for b in budgets:
        cat = b['category']
        limit = float(b['monthly_limit'])
        spent = actual_spent.get(cat, 0.0)
        daily_rate = spent / elapsed_days
        projected_spend = daily_rate * total_days_in_month
        
        if spent < limit and projected_spend > limit:
            budget_warnings.append(f"📊 **{cat} Budget**: Projected to exceed limit of ₹{limit:,.2f} by **₹{projected_spend - limit:,.2f}** this month.")
        elif spent >= limit:
            budget_warnings.append(f"🚨 **{cat} Budget**: Already exceeded limit of ₹{limit:,.2f} by **₹{spent - limit:,.2f}**!")

    active_alerts = overdue_bills + budget_warnings + maturing_investments
    
    if active_alerts:
        st.markdown("""
        <div style="background: rgba(239, 68, 68, 0.05); border: 1px solid rgba(239, 68, 68, 0.25); border-radius: 12px; padding: 20px; margin-bottom: 25px; box-shadow: 0 4px 15px rgba(239, 68, 68, 0.05);">
            <h4 style="color: #EF4444; margin-top: 0px; font-weight: 700; margin-bottom: 12px; display: flex; align-items: center; gap: 8px;">
                🔔 Actionable Alerts & Notifications Center
            </h4>
            <div style="font-size: 0.95rem; line-height: 1.6;">
        """, unsafe_allow_html=True)
        for alert in active_alerts:
            st.markdown(f"<div style='margin-bottom: 8px; color: #F3F4F6;'>{alert}</div>", unsafe_allow_html=True)
        st.markdown("""
            </div>
        </div>
        """, unsafe_allow_html=True)

    # Calculate metrics
    this_month_start = date(today.year, today.month, 1)
    
    # Filter expenses this month
    monthly_expenses = [float(e['amount']) for e in expenses if e['expense_date'] >= this_month_start]
    total_monthly_expenses = sum(monthly_expenses)
    
    # Filter savings this month
    monthly_savings = [float(s['amount']) for s in savings if s['savings_date'] >= this_month_start]
    total_monthly_savings = sum(monthly_savings)

    # Total savings overall (Savings till Date)
    total_savings_overall = sum([float(s['amount']) for s in savings])

    # Savings Rate: Savings / (Savings + Expenses)
    total_flow = total_monthly_savings + total_monthly_expenses
    savings_rate = (total_monthly_savings / total_flow * 100) if total_flow > 0 else 0.0

    # Calculate depreciated home assets value
    total_assets_val = 0.0
    for asset in home_assets:
        price = float(asset['purchase_price'])
        rate = float(asset['depreciation_rate'])
        p_date = asset['purchase_date']
        if isinstance(p_date, str):
            p_date = datetime.strptime(p_date, "%Y-%m-%d").date()
        days_elapsed = (date.today() - p_date).days
        years_elapsed = max(0.0, days_elapsed / 365.25)
        current_val = price * ((1.0 - rate / 100.0) ** years_elapsed)
        total_assets_val += current_val

    # Exclude PPF, SSY, FD/RD, and PF from the general savings ledger sum to avoid double counting
    exclude_cats = ('Public Provident Fund (PPF)', 'Sukanya Samriddhi Yojana (SSY)', 'Fixed/Recurring Deposit', 'Provident Fund (PF)')
    total_general_savings = sum(float(s['amount']) for s in savings if s['category'] not in exclude_cats)
    total_pf = sum(float(s['amount']) for s in savings if s['category'] == 'Provident Fund (PF)')
    total_ppf = sum(float(a['current_balance']) for a in user_ppf)
    total_ssy = sum(float(a['current_balance']) for a in user_ssy)
    total_fds = sum(float(fd['current_balance']) for fd in user_fds)

    total_assets = total_general_savings + total_pf + total_ppf + total_ssy + total_fds + total_assets_val

    total_loans_outstanding = sum([float(l['outstanding_amount']) for l in user_loans])
    total_cc_outstanding = sum([float(c['outstanding_balance']) for c in user_cards])
    total_liabilities = total_loans_outstanding + total_cc_outstanding
    
    net_worth = total_assets - total_liabilities

    # Calculate wealth score
    wealth_score, score_details = calculate_wealth_score(
        user_id, expenses, savings, bills, goals, user_loans, user_cards,
        user_ppf, user_ssy, user_fds, home_assets, budgets, total_assets, total_liabilities
    )

    # Render Wealth Score speedometer and details side-by-side
    st.markdown('<div style="background: rgba(17, 24, 39, 0.4); border: 1px solid rgba(255, 255, 255, 0.05); border-radius: 16px; padding: 20px; margin-bottom: 25px; box-shadow: 0 8px 32px 0 rgba(0, 0, 0, 0.37);">', unsafe_allow_html=True)
    g_col1, g_col2 = st.columns([1, 1.2])
    with g_col1:
        gauge_fig = draw_gauge_chart(wealth_score)
        st.plotly_chart(gauge_fig, use_container_width=True, config={'displayModeBar': False})
    with g_col2:
        st.markdown('<h3 style="margin-top: 0px; font-weight: 700; color: #F3F4F6;">🛡️ Financial Health Score Breakdown</h3>', unsafe_allow_html=True)
        st.markdown('<p style="font-size: 0.9rem; color: #9CA3AF; margin-bottom: 15px;">Your Wealth Score is a dynamic indicator calculated based on your budget discipline, assets, liabilities, emergency fund progress, and bills.</p>', unsafe_allow_html=True)
        
        # Display list of details
        for label, desc in score_details:
            st.markdown(f"""
            <div style="display: flex; justify-content: space-between; align-items: center; border-bottom: 1px solid rgba(255,255,255,0.05); padding: 6px 0;">
                <span style="font-weight: 600; color: #F3F4F6; font-size: 0.9rem;">{label}</span>
                <span style="color: #D1D5DB; font-size: 0.85rem;">{desc}</span>
            </div>
            """, unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)

    # Display KPI Cards
    col1, col2, col3, col4, col5 = st.columns(5)
    
    with col1:
        st.markdown('<div class="metric-card">', unsafe_allow_html=True)
        st.metric(
            label="Expenses (This Month)", 
            value=f"₹{total_monthly_expenses:,.2f}",
            delta="- Active tracking"
        )
        st.markdown('</div>', unsafe_allow_html=True)
        
    with col2:
        st.markdown('<div class="metric-card">', unsafe_allow_html=True)
        st.metric(
            label="Savings (This Month)", 
            value=f"₹{total_monthly_savings:,.2f}",
            delta=f"Savings Rate: {savings_rate:.1f}%",
            delta_color="normal"
        )
        st.markdown('</div>', unsafe_allow_html=True)
        
    with col3:
        st.markdown('<div class="metric-card">', unsafe_allow_html=True)
        st.metric(
            label="Savings till Date", 
            value=f"₹{total_savings_overall:,.2f}",
            delta="+ Accumulated"
        )
        st.markdown('</div>', unsafe_allow_html=True)
        
    with col4:
        st.markdown('<div class="metric-card">', unsafe_allow_html=True)
        st.metric(
            label="Net Worth", 
            value=f"₹{net_worth:,.2f}",
            delta=f"Assets: ₹{total_assets:,.0f} | Debt: ₹{total_liabilities:,.0f}",
            delta_color="normal"
        )
        st.markdown('</div>', unsafe_allow_html=True)
        
    with col5:
        st.markdown('<div class="metric-card">', unsafe_allow_html=True)
        st.metric(
            label="Outstanding Liabilities", 
            value=f"₹{total_liabilities:,.2f}",
            delta=f"Loans: ₹{total_loans_outstanding:,.0f} | CC: ₹{total_cc_outstanding:,.0f}",
            delta_color="inverse"
        )
        st.markdown('</div>', unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)

    # Charts Section
    st.subheader("📊 Transaction Flow & Category Breakdown")
    c_col1, c_col2 = st.columns([2, 1])

    # Convert expenses and savings to DataFrames for easy Plotly handling
    df_exp = pd.DataFrame(expenses) if expenses else pd.DataFrame(columns=['expense_date', 'amount', 'category'])
    df_sav = pd.DataFrame(savings) if savings else pd.DataFrame(columns=['savings_date', 'amount', 'category'])

    if not df_exp.empty:
        df_exp['expense_date'] = pd.to_datetime(df_exp['expense_date'])
        df_exp['amount'] = df_exp['amount'].astype(float)
    if not df_sav.empty:
        df_sav['savings_date'] = pd.to_datetime(df_sav['savings_date'])
        df_sav['amount'] = df_sav['amount'].astype(float)

    # 1. Flow line chart
    with c_col1:
        if not df_exp.empty or not df_sav.empty:
            # Combine weekly
            weekly_exp = df_exp.groupby(pd.Grouper(key='expense_date', freq='W-MON'))['amount'].sum().reset_index() if not df_exp.empty else pd.DataFrame(columns=['expense_date', 'amount'])
            weekly_exp.columns = ['Date', 'Expenses']
            
            weekly_sav = df_sav.groupby(pd.Grouper(key='savings_date', freq='W-MON'))['amount'].sum().reset_index() if not df_sav.empty else pd.DataFrame(columns=['savings_date', 'amount'])
            weekly_sav.columns = ['Date', 'Savings']
            
            flow_df = pd.merge(weekly_exp, weekly_sav, on='Date', how='outer').fillna(0.0)
            flow_df = flow_df.sort_values('Date')
            
            fig_flow = go.Figure()
            fig_flow.add_trace(go.Scatter(
                x=flow_df['Date'], y=flow_df['Expenses'],
                mode='lines', name='Expenses',
                line=dict(color='#EF4444', width=3),
                fill='tozeroy', fillcolor='rgba(239, 68, 68, 0.1)'
            ))
            fig_flow.add_trace(go.Scatter(
                x=flow_df['Date'], y=flow_df['Savings'],
                mode='lines', name='Savings',
                line=dict(color='#10B981', width=3),
                fill='tozeroy', fillcolor='rgba(16, 185, 129, 0.1)'
            ))
            fig_flow.update_layout(
                title="Weekly Expenses vs Savings Flow",
                height=350,
                hovermode="x unified",
                margin=dict(l=10, r=10, t=40, b=10)
            )
            st.plotly_chart(style_plotly_chart(fig_flow), use_container_width=True)
        else:
            st.warning("No transactional data to plot.")

    # 2. Expense Category breakdown (Donut)
    with c_col2:
        if not df_exp.empty:
            fig_pie = px.pie(
                df_exp, values='amount', names='category',
                hole=0.4,
                color_discrete_sequence=px.colors.qualitative.Pastel
            )
            fig_pie.update_layout(
                title="Expense Categories Distribution",
                height=350,
                margin=dict(l=10, r=10, t=40, b=10),
                legend=dict(orientation="h", yanchor="bottom", y=-0.2, xanchor="center", x=0.5)
            )
            st.plotly_chart(style_plotly_chart(fig_pie), use_container_width=True)
        else:
            st.warning("No expense category data.")

    st.markdown("<br><br>", unsafe_allow_html=True)

    # Machine Learning predictions & analysis section
    st.subheader("🤖 Machine Learning & Predictive Projections")
    
    ml_tabs = st.tabs(["🔮 Expense Forecasting", "📈 Savings Growth Projection", "🚨 Anomalies & Risk Analysis"])
    
    # ML Tab 1: Expense Forecasting
    with ml_tabs[0]:
        st.markdown("#### Time-Series Expense Forecast")
        st.markdown("""
        Using historical expense records, this model fits a **Linear Regression Trendline** on your weekly spending aggregates
        to project future daily expenses for the next 30 days and alerts you if spending trends are expanding.
        """)
        
        forecast_res, err = ml_models.forecast_expenses(expenses)
        
        if err:
            st.info(err)
        else:
            fc_data = forecast_res['data']
            monthly_proj = forecast_res['monthly_projection']
            slope = forecast_res['slope']
            
            f_col1, f_col2 = st.columns([1, 2])
            with f_col1:
                st.markdown("<br>", unsafe_allow_html=True)
                # Formulate dynamic delta label with rupee prefix
                delta_sign = "+" if slope >= 0 else "-"
                st.metric(
                    label="Projected Expenses (Next 30 Days)",
                    value=f"₹{monthly_proj:,.2f}",
                    delta=f"{delta_sign}₹{abs(slope * 4.3):,.2f} / month trend"
                )
                
                if slope > 0:
                    st.warning("⚠️ **Upward Spending Trend:** Your expenses are showing an upward growth trend. Review luxury categories to curtail spending.")
                else:
                    st.success("✅ **Downward Spending Trend:** Good job! Your aggregate weekly expenses are currently decreasing.")
                    
            with f_col2:
                # Plotly forecast line
                fig_forecast = go.Figure()
                
                hist_data = fc_data[fc_data['type'] == 'Historical']
                fore_data = fc_data[fc_data['type'] == 'Forecasted']
                
                # Add historical trace
                fig_forecast.add_trace(go.Scatter(
                    x=hist_data['week'], y=hist_data['amount'],
                    mode='lines+markers', name='Historical Weekly Expense',
                    line=dict(color='#6366F1', width=3)
                ))
                
                # Connect last historical to first forecasted trace for visual continuity
                conn_date = [hist_data['week'].max(), fore_data['week'].min()]
                conn_amt = [hist_data['amount'].iloc[-1], fore_data['amount'].iloc[0]]
                fig_forecast.add_trace(go.Scatter(
                    x=conn_date, y=conn_amt,
                    mode='lines', name='Transition',
                    line=dict(color='#8B5CF6', width=2, dash='dash'),
                    showlegend=False
                ))
                
                # Add forecast trace
                fig_forecast.add_trace(go.Scatter(
                    x=fore_data['week'], y=fore_data['amount'],
                    mode='lines+markers', name='Projected Weekly Expense',
                    line=dict(color='#EC4899', width=3, dash='dash')
                ))
                
                fig_forecast.update_layout(
                    title="Weekly Expense Forecasting Model",
                    height=300,
                    margin=dict(l=10, r=10, t=30, b=10)
                )
                st.plotly_chart(style_plotly_chart(fig_forecast), use_container_width=True)

    # ML Tab 2: Savings Growth Projection
    with ml_tabs[1]:
        st.markdown("#### Compound Interest Projections")
        st.markdown("""
        Project your savings growth dynamics by entering custom yield interest rates.
        This simulator takes your overall total savings, calculates your current monthly savings velocity,
        and applies compounding interest monthly.
        """)
        
        # Calculate monthly savings rate dynamically (average past 3 months)
        if not df_sav.empty:
            today_ts = pd.Timestamp(today)
            df_sav_3m = df_sav[df_sav['savings_date'] >= (today_ts - timedelta(days=90))]
            monthly_sav_rate = float(df_sav_3m['amount'].sum() / 3.0) if not df_sav_3m.empty else 0.0
        else:
            monthly_sav_rate = 0.0

        p_col1, p_col2 = st.columns([1, 2])
        
        with p_col1:
            st.markdown("**Simulate Projections**")
            current_savings_input = st.number_input("Current Savings (₹)", min_value=0.0, value=max(100.0, total_savings_overall), step=500.0)
            monthly_deposit_input = st.number_input("Estimated Monthly Deposit (₹)", min_value=0.0, value=max(50.0, monthly_sav_rate), step=50.0)
            interest_rate_pct = st.slider("Expected Annual Yield (%)", min_value=0.0, max_value=20.0, value=6.0, step=0.5)
            years_input = st.slider("Projection Timeline (Years)", min_value=1, max_value=15, value=5)

        with p_col2:
            growth_df = ml_models.project_savings_growth(
                current_savings_input,
                monthly_deposit_input,
                interest_rate_pct / 100.0,
                years_input
            )
            
            future_value = growth_df['Projected Savings'].iloc[-1]
            total_contributed = current_savings_input + (monthly_deposit_input * years_input * 12)
            interest_earned = future_value - total_contributed

            fig_growth = px.area(
                growth_df, x='Date', y='Projected Savings',
                color_discrete_sequence=['#10B981']
            )
            fig_growth.update_layout(
                title=f"Savings Growth Forecast: ₹{future_value:,.2f} in {years_input} Years",
                height=320,
                margin=dict(l=10, r=10, t=30, b=10)
            )
            st.plotly_chart(style_plotly_chart(fig_growth), use_container_width=True)
            
            # Sub-metrics details
            s_col1, s_col2 = st.columns(2)
            s_col1.metric("Total Deposits", f"₹{total_contributed:,.2f}")
            s_col2.metric("Interest Earned", f"₹{interest_earned:,.2f}", delta=f"{interest_earned/total_contributed*100:.1f}% Yield Ratio")

    # ML Tab 3: Anomalies & Risk Analysis
    with ml_tabs[2]:
        st.markdown("#### Statistical Spending Anomalies")
        st.markdown("""
        We analyze your individual expense transactions across all categories using moving averages. 
        Transactions that exceed **2 standard deviations** (Z-Score > 2.0) above your average spending limit in that category 
        are flagged as anomalies.
        """)
        
        anomalies = ml_models.detect_expense_anomalies(expenses)
        
        if not anomalies:
            st.success("✅ **Healthy Spending Profile:** No statistical anomalies or unusual expense spikes detected in the database. Excellent budget discipline!")
        else:
            st.warning(f"⚠️ **Spike Warning:** We detected **{len(anomalies)}** transaction spikes that exceed your typical category baseline. Review them below:")
            
            # Convert to DataFrame for presentation
            anom_data = []
            for anom in anomalies:
                anom_data.append({
                    "Date": anom['expense_date'].strftime("%Y-%m-%d") if isinstance(anom['expense_date'], (date, datetime)) else str(anom['expense_date']),
                    "Category": anom['category'],
                    "Amount": f"₹{anom['amount']:.2f}",
                    "Description": anom['description'],
                    "Typical Category Avg": f"₹{anom['category_mean']:.2f}",
                    "Deviation Ratio": f"{anom['z_score']:.1f}x Standard Dev"
                })
            
            st.dataframe(
                pd.DataFrame(anom_data), 
                use_container_width=True,
                hide_index=True
            )
            
            # Display chart highlighting anomalies in relation to general expenses
            df_exp['is_anomaly'] = df_exp['id'].isin([a['id'] for a in anomalies])
            fig_anomaly_scatter = px.scatter(
                df_exp, x='expense_date', y='amount', color='is_anomaly',
                color_discrete_map={True: '#EF4444', False: '#6366F1'},
                labels={'is_anomaly': 'Flagged Anomaly', 'amount': 'Amount (₹)', 'expense_date': 'Date'},
                title="Expense Spikes Visualization"
            )
            fig_anomaly_scatter.update_traces(marker=dict(size=10, opacity=0.8))
            fig_anomaly_scatter.update_layout(height=250, margin=dict(l=10, r=10, t=30, b=10))
            st.plotly_chart(style_plotly_chart(fig_anomaly_scatter), use_container_width=True)

    # 4. Net Savings & Active Liabilities Summary
    st.markdown("<br><hr>", unsafe_allow_html=True)
    
    # Check if we should render columns
    if user_loans or user_cards or user_insurances or user_ppf or user_fds:
        col_left, col_right = st.columns([2, 1])
    else:
        col_left = st.container()
        col_right = None
        
    with col_left:
        if not df_sav.empty:
            st.subheader("📈 Net Savings Accumulated till Date")
            st.markdown("Tracks the cumulative growth of your savings deposits timeline (including Provident Fund additions).")
            
            # Sort and cumulative sum
            df_growth = df_sav.groupby('savings_date')['amount'].sum().reset_index().sort_values('savings_date')
            df_growth['Cumulative Savings (₹)'] = df_growth['amount'].cumsum()
            
            fig_cum_growth = px.area(
                df_growth, x='savings_date', y='Cumulative Savings (₹)',
                labels={'savings_date': 'Date', 'Cumulative Savings (₹)': 'Total Accumulated Savings (₹)'},
                color_discrete_sequence=['#10B981']
            )
            fig_cum_growth.update_layout(
                height=300,
                margin=dict(l=10, r=10, t=30, b=10),
                hovermode="x unified"
            )
            st.plotly_chart(style_plotly_chart(fig_cum_growth), use_container_width=True)
        else:
            st.info("No savings history to plot.")
            
    if col_right is not None:
        with col_right:
            st.subheader("💼 Portfolio & Liabilities Details")
            st.markdown("Summary of your current assets, loans, and card balances.")
            
            if user_loans:
                st.markdown("<div style='font-size: 0.9rem; font-weight: bold; color: #9CA3AF; margin-bottom: 8px;'>Active Loan Accounts</div>", unsafe_allow_html=True)
                for loan in user_loans:
                    name = loan['loan_name']
                    outstanding = float(loan['outstanding_amount'])
                    rate = float(loan['interest_rate'])
                    yrs_left = float(loan['years_left'])
                    
                    st.markdown(f"""
                    <div style='background-color: #171E2E; padding: 15px; border-radius: 8px; border: 1px solid rgba(255,255,255,0.05); margin-bottom: 12px;'>
                        <div style='font-weight: bold; color: #F3F4F6; font-size: 1rem; margin-bottom: 6px;'>🏠 {name}</div>
                        <div style='display: flex; justify-content: space-between; font-size: 0.85rem; margin-bottom: 4px;'>
                            <span style='color: #9CA3AF;'>Home Loan Left:</span>
                            <strong style='color: #EF4444;'>₹{outstanding:,.2f}</strong>
                        </div>
                        <div style='display: flex; justify-content: space-between; font-size: 0.85rem; margin-bottom: 4px;'>
                            <span style='color: #9CA3AF;'>Interest Rate:</span>
                            <strong style='color: #F3F4F6;'>{rate:.2f}% p.a.</strong>
                        </div>
                        <div style='display: flex; justify-content: space-between; font-size: 0.85rem;'>
                            <span style='color: #9CA3AF;'>Years Remaining:</span>
                            <strong style='color: #F3F4F6;'>{yrs_left:.1f} Years</strong>
                        </div>
                    </div>
                    """, unsafe_allow_html=True)
                    
            if user_cards:
                st.markdown("<div style='font-size: 0.9rem; font-weight: bold; color: #9CA3AF; margin-bottom: 8px; margin-top: 15px;'>Active Credit Cards</div>", unsafe_allow_html=True)
                for card in user_cards:
                    name = card['card_name']
                    outstanding = float(card['outstanding_balance'])
                    limit = float(card['credit_limit'])
                    
                    st.markdown(f"""
                    <div style='background-color: #171E2E; padding: 15px; border-radius: 8px; border: 1px solid rgba(255,255,255,0.05); margin-bottom: 12px;'>
                        <div style='font-weight: bold; color: #F3F4F6; font-size: 1rem; margin-bottom: 6px;'>💳 {name}</div>
                        <div style='display: flex; justify-content: space-between; font-size: 0.85rem; margin-bottom: 4px;'>
                            <span style='color: #9CA3AF;'>Outstanding Balance:</span>
                            <strong style='color: #EF4444;'>₹{outstanding:,.2f}</strong>
                        </div>
                        <div style='display: flex; justify-content: space-between; font-size: 0.85rem;'>
                            <span style='color: #9CA3AF;'>Available Limit:</span>
                            <strong style='color: #10B981;'>₹{(limit - outstanding):,.2f}</strong>
                        </div>
                    </div>
                    """, unsafe_allow_html=True)
                    
            if user_insurances:
                st.markdown("<div style='font-size: 0.9rem; font-weight: bold; color: #9CA3AF; margin-bottom: 8px; margin-top: 15px;'>Active Insurance Policies</div>", unsafe_allow_html=True)
                for policy in user_insurances:
                    name = policy['policy_name']
                    ins_type = policy['insurance_type']
                    premium = float(policy['premium_amount'])
                    frequency = policy['premium_frequency']
                    due_date = policy['next_due_date']
                    
                    st.markdown(f"""
                    <div style='background-color: #171E2E; padding: 15px; border-radius: 8px; border: 1px solid rgba(255,255,255,0.05); margin-bottom: 12px;'>
                        <div style='font-weight: bold; color: #F3F4F6; font-size: 1rem; margin-bottom: 6px;'>🛡️ {name} ({ins_type})</div>
                        <div style='display: flex; justify-content: space-between; font-size: 0.85rem; margin-bottom: 4px;'>
                            <span style='color: #9CA3AF;'>Premium ({frequency}):</span>
                            <strong style='color: #F3F4F6;'>₹{premium:,.2f}</strong>
                        </div>
                        <div style='display: flex; justify-content: space-between; font-size: 0.85rem;'>
                            <span style='color: #9CA3AF;'>Next Due:</span>
                            <strong style='color: #F59E0B;'>{due_date}</strong>
                        </div>
                    </div>
                    """, unsafe_allow_html=True)
                    
            if user_ppf:
                st.markdown("<div style='font-size: 0.9rem; font-weight: bold; color: #9CA3AF; margin-bottom: 8px; margin-top: 15px;'>PPF Accounts</div>", unsafe_allow_html=True)
                for ppf in user_ppf:
                    name = ppf['account_name']
                    balance = float(ppf['current_balance'])
                    
                    st.markdown(f"""
                    <div style='background-color: #171E2E; padding: 15px; border-radius: 8px; border: 1px solid rgba(255,255,255,0.05); margin-bottom: 12px;'>
                        <div style='font-weight: bold; color: #F3F4F6; font-size: 1rem; margin-bottom: 6px;'>💸 {name}</div>
                        <div style='display: flex; justify-content: space-between; font-size: 0.85rem; margin-bottom: 4px;'>
                            <span style='color: #9CA3AF;'>Current Balance:</span>
                            <strong style='color: #10B981;'>₹{balance:,.2f}</strong>
                        </div>
                        <div style='display: flex; justify-content: space-between; font-size: 0.85rem;'>
                            <span style='color: #9CA3AF;'>Interest Rate:</span>
                            <strong style='color: #F3F4F6;'>7.10% p.a.</strong>
                        </div>
                    </div>
                    """, unsafe_allow_html=True)
                    
            if user_fds:
                st.markdown("<div style='font-size: 0.9rem; font-weight: bold; color: #9CA3AF; margin-bottom: 8px; margin-top: 15px;'>Fixed & Recurring Deposits</div>", unsafe_allow_html=True)
                for fd in user_fds:
                    name = fd['bank_name']
                    dep_type = fd['deposit_type']
                    balance = float(fd['current_balance'])
                    rate = float(fd['interest_rate'])
                    tenure = fd['tenure_months']
                    
                    st.markdown(f"""
                    <div style='background-color: #171E2E; padding: 15px; border-radius: 8px; border: 1px solid rgba(255,255,255,0.05); margin-bottom: 12px;'>
                        <div style='font-weight: bold; color: #F3F4F6; font-size: 1rem; margin-bottom: 6px;'>🏦 {name} ({dep_type})</div>
                        <div style='display: flex; justify-content: space-between; font-size: 0.85rem; margin-bottom: 4px;'>
                            <span style='color: #9CA3AF;'>Active Balance:</span>
                            <strong style='color: #10B981;'>₹{balance:,.2f}</strong>
                        </div>
                        <div style='display: flex; justify-content: space-between; font-size: 0.85rem; margin-bottom: 4px;'>
                            <span style='color: #9CA3AF;'>Interest Rate:</span>
                            <strong style='color: #F3F4F6;'>{rate:.2f}% p.a.</strong>
                        </div>
                        <div style='display: flex; justify-content: space-between; font-size: 0.85rem;'>
                            <span style='color: #9CA3AF;'>Tenure:</span>
                            <strong style='color: #F3F4F6;'>{tenure} Months</strong>
                        </div>
                    </div>
                    """, unsafe_allow_html=True)
