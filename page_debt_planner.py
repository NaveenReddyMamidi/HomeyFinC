import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from datetime import datetime, date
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

def simulate_repayment(debts_input, extra_payment, method="Avalanche"):
    """
    Simulates repayment of debts.
    debts_input is a list of dicts: {'name', 'balance', 'rate', 'min_payment'}
    method is 'Snowball' (sort by balance asc) or 'Avalanche' (sort by rate desc).
    """
    import copy
    debts = copy.deepcopy(debts_input)
    
    # Cap months to prevent infinite loop
    max_months = 360
    records = []
    
    total_min_payment = sum(d['min_payment'] for d in debts)
    monthly_budget = total_min_payment + extra_payment
    
    month = 0
    total_interest_paid = 0.0
    
    # Record starting point
    records.append({
        'Month': month,
        'Total Balance': sum(d['balance'] for d in debts),
        'Interest Paid': 0.0
    })
    
    while sum(d['balance'] for d in debts) > 0 and month < max_months:
        month += 1
        interest_this_month = 0.0
        
        # 1. Apply monthly interest first
        for d in debts:
            if d['balance'] > 0:
                interest = d['balance'] * ((d['rate'] / 100.0) / 12.0)
                d['balance'] += interest
                interest_this_month += interest
                total_interest_paid += interest
                
        # 2. Make minimum payments
        cash_spent = 0.0
        for d in debts:
            if d['balance'] > 0:
                payment = min(d['balance'], d['min_payment'])
                d['balance'] -= payment
                cash_spent += payment
                
        # 3. Apply extra payment to selected target
        extra_available = max(0.0, monthly_budget - cash_spent)
        
        if extra_available > 0 and sum(d['balance'] for d in debts) > 0:
            # Sort active debts according to selected method
            if method == "Avalanche":
                # Sort descending by rate
                active_debts = sorted([d for d in debts if d['balance'] > 0], key=lambda x: x['rate'], reverse=True)
            else: # Snowball
                # Sort ascending by balance
                active_debts = sorted([d for d in debts if d['balance'] > 0], key=lambda x: x['balance'])
                
            for target in active_debts:
                if extra_available <= 0:
                    break
                pay_extra = min(target['balance'], extra_available)
                target['balance'] -= pay_extra
                extra_available -= pay_extra
                cash_spent += pay_extra
                
        total_bal = sum(d['balance'] for d in debts)
        records.append({
            'Month': month,
            'Total Balance': total_bal,
            'Interest Paid': total_interest_paid
        })
        
    return records, total_interest_paid, month

def render_debt_planner():
    st.title("🏠 Debt Paydown Planner (Snowball vs. Avalanche)")
    st.markdown("---")

    user_id = st.session_state['user_id']

    # Fetch debts from DB
    try:
        loans = db_manager.get_loans(user_id)
        credit_cards = db_manager.get_credit_cards(user_id)
    except Exception as e:
        st.error(f"Error fetching loans/card details: {e}")
        return

    # Filter out paid loans/CC
    active_loans = [l for l in loans if float(l['outstanding_amount']) > 0]
    active_cards = [c for c in credit_cards if float(c['outstanding_balance']) > 0]

    if not active_loans and not active_cards:
        st.success("🎉 **Debt-Free Alert:** You have no outstanding loans or credit card balances in the database! Excellent financial health.")
        st.info("To simulate this page, you can seed mock loan records or credit cards using the Dashboard Seeder or create them inside the liabilities manager.")
        return

    # Compile the list of debts
    # Credit cards default to 36% p.a. interest, and 5% minimum payment (min ₹500)
    debts_list = []
    
    for l in active_loans:
        debts_list.append({
            'name': f"🏠 Loan: {l['loan_name']}",
            'balance': float(l['outstanding_amount']),
            'rate': float(l['interest_rate']),
            'min_payment': float(l['monthly_emi'])
        })
        
    for c in active_cards:
        bal = float(c['outstanding_balance'])
        debts_list.append({
            'name': f"💳 Card: {c['card_name']}",
            'balance': bal,
            'rate': 36.0, # Standard CC rollover rate approximation
            'min_payment': max(500.0, bal * 0.05) # Min due is typically 5% of balance
        })

    # Summary metric of current debts
    total_debt = sum(d['balance'] for d in debts_list)
    total_min_payments = sum(d['min_payment'] for d in debts_list)

    st.subheader("📊 Debt Portfolio Overview")
    
    col_k1, col_k2, col_k3 = st.columns(3)
    col_k1.metric("Total Outstanding Debt", f"₹{total_debt:,.2f}")
    col_k2.metric("Total Minimum Dues / EMIs", f"₹{total_min_payments:,.2f}/month")
    col_k3.metric("Number of Active Debts", f"{len(debts_list)} Accounts")

    # Present list of debts
    df_debts = pd.DataFrame(debts_list)
    df_debts_display = df_debts.copy()
    df_debts_display.columns = ['Account Name', 'Outstanding Balance (₹)', 'Interest Rate (% p.a.)', 'Min Monthly Payment (₹)']
    st.dataframe(
        df_debts_display.style.format({
            'Outstanding Balance (₹)': '₹{:,.2f}',
            'Interest Rate (% p.a.)': '{:.2f}%',
            'Min Monthly Payment (₹)': '₹{:,.2f}'
        }),
        use_container_width=True,
        hide_index=True
    )

    st.markdown("<br><hr>", unsafe_allow_html=True)
    st.subheader("💡 Paydown Acceleration Simulator")

    sim_col1, sim_col2 = st.columns([1.1, 2])

    with sim_col1:
        st.markdown("**Acceleration Parameters**")
        st.markdown(f"Your mandatory minimum payment is **₹{total_min_payments:,.2f}** per month.")
        
        extra_pay = st.number_input(
            "Add Extra Monthly Payment (₹)", 
            min_value=0.0, 
            value=max(1000.0, total_min_payments * 0.1), # Default to 10% of EMI
            step=500.0,
            help="Additional money you can allocate every month strictly for paying off debt quicker."
        )

        st.markdown("""
        **Strategy Definitions:**
        - **Debt Avalanche (Interest-Optimized)**:
          Prioritizes paying off debt with the **highest interest rate** first. Mathematically saves the most interest.
        - **Debt Snowball (Behavioral-Optimized)**:
          Prioritizes paying off debt with the **smallest balance** first. Creates quick psychological wins as accounts close.
        """)

    with sim_col2:
        # Run simulations
        snow_records, snow_interest, snow_months = simulate_repayment(debts_list, extra_pay, "Snowball")
        av_records, av_interest, av_months = simulate_repayment(debts_list, extra_pay, "Avalanche")
        
        # Compare outcomes
        interest_saved = abs(snow_interest - av_interest)
        months_diff = abs(snow_months - av_months)
        
        st.markdown("#### Repayment Strategy Comparison")

        res_col1, res_col2 = st.columns(2)
        
        with res_col1:
            st.markdown(f"""
            <div style='background-color: rgba(245, 158, 11, 0.05); padding: 18px; border-radius: 10px; border: 1px solid rgba(245, 158, 11, 0.2); text-align: center;'>
                <strong style='color: #F59E0B; font-size: 1.1rem;'>❄️ Debt Snowball</strong><br>
                <h3 style='margin: 8px 0; color: #F3F4F6;'>{snow_months} Months</h3>
                <span style='font-size: 0.85rem; color: #9CA3AF;'>Total Interest: ₹{snow_interest:,.2f}</span>
            </div>
            """, unsafe_allow_html=True)
            
        with res_col2:
            st.markdown(f"""
            <div style='background-color: rgba(16, 185, 129, 0.05); padding: 18px; border-radius: 10px; border: 1px solid rgba(16, 185, 129, 0.2); text-align: center;'>
                <strong style='color: #10B981; font-size: 1.1rem;'>⚡ Debt Avalanche</strong><br>
                <h3 style='margin: 8px 0; color: #F3F4F6;'>{av_months} Months</h3>
                <span style='font-size: 0.85rem; color: #9CA3AF;'>Total Interest: ₹{av_interest:,.2f}</span>
            </div>
            """, unsafe_allow_html=True)

        st.markdown("<br>", unsafe_allow_html=True)

        # Recommendation message
        if av_interest < snow_interest:
            st.success(f"✅ **Avalanche is Optimal:** By prioritizing high-interest debts, the **Avalanche** method saves you **₹{interest_saved:,.2f}** in interest costs and frees you **{months_diff} months** earlier compared to Snowball.")
        elif snow_interest < av_interest:
            st.success(f"✅ **Snowball is Optimal:** In your specific debt mix, the **Snowball** method saves you **₹{interest_saved:,.2f}** in interest and frees you **{months_diff} months** earlier.")
        else:
            st.info("ℹ️ Both methods result in the exact same interest payments and payoff timeline for your debt mix.")

    # Chart showing paydown curve
    st.markdown("<br>", unsafe_allow_html=True)
    st.subheader("📈 Debt Repayment Projection Chart")

    df_snow = pd.DataFrame(snow_records)
    df_av = pd.DataFrame(av_records)
    
    fig = go.Figure()
    
    fig.add_trace(go.Scatter(
        x=df_snow['Month'], 
        y=df_snow['Total Balance'],
        mode='lines', 
        name='Debt Snowball Repayment',
        line=dict(color='#F59E0B', width=3)
    ))
    
    fig.add_trace(go.Scatter(
        x=df_av['Month'], 
        y=df_av['Total Balance'],
        mode='lines', 
        name='Debt Avalanche Repayment',
        line=dict(color='#10B981', width=3)
    ))

    fig.update_layout(
        title="Repayment Curve: Snowball vs Avalanche Balance over Time",
        height=320,
        hovermode="x unified",
        xaxis_title="Timeline (Months)",
        yaxis_title="Outstanding Balance (₹)",
        margin=dict(l=10, r=10, t=40, b=10)
    )
    
    st.plotly_chart(style_plotly_chart(fig), use_container_width=True)

    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown("""
    <div style="background-color: rgba(99, 102, 241, 0.06); border: 1px solid rgba(99, 102, 241, 0.15); border-radius: 8px; padding: 15px; font-size: 0.85rem; color: #9CA3AF;">
        💡 <strong>Advisor Tip:</strong> While <strong>Avalanche</strong> is mathematically superior, the best strategy is the one you can stick to. If you need immediate motivation to remain disciplined, choose <strong>Snowball</strong> to pay off smaller debts first. Otherwise, choose <strong>Avalanche</strong> to minimize interest payments.
    </div>
    """, unsafe_allow_html=True)
