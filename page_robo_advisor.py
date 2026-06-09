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

def render_robo_advisor():
    st.title("📉 Robo-Advisor Portfolio Rebalancer")
    st.markdown("---")

    user_id = st.session_state['user_id']

    # --- 1. Fetch Actual Asset Allocations ---
    try:
        savings = db_manager.get_savings(user_id)
        ppf = db_manager.get_ppf_accounts(user_id)
        fds = db_manager.get_fixed_deposits(user_id)
        ssy = db_manager.get_ssy_accounts(user_id)
        home_assets = db_manager.get_home_assets(user_id)
    except Exception as e:
        st.error(f"Error fetching portfolio details: {e}")
        return

    # Categorize holdings into Equity, Debt, Gold, Cash
    # 1. Cash: normal Savings Account, Cash savings
    # 2. Equity: Stocks, Mutual Funds, Crypto
    # 3. Debt: PPF, FDs, RDs, PF
    # 4. Gold: Gold/Jewelry assets from home_assets
    
    val_cash = 0.0
    val_equity = 0.0
    val_debt = 0.0
    val_gold = 0.0
    
    exclude_cats = ('Public Provident Fund (PPF)', 'Sukanya Samriddhi Yojana (SSY)', 'Fixed/Recurring Deposit', 'Provident Fund (PF)')
    
    for s in savings:
        cat = s['category']
        amt = float(s['amount'])
        
        if cat in ['Stocks', 'Mutual Funds', 'Crypto']:
            val_equity += amt
        elif cat in ['Savings Account', 'Cash']:
            val_cash += amt
        elif cat == 'Provident Fund (PF)':
            val_debt += amt
        elif cat not in exclude_cats:
            # Fallback for custom savings categories
            val_cash += amt
            
    val_ppf = sum(float(p['current_balance']) for p in ppf)
    val_fds = sum(float(fd['current_balance']) for fd in fds)
    val_ssy = sum(float(s['current_balance']) for s in ssy)
    val_debt += (val_ppf + val_fds + val_ssy)

    for asset in home_assets:
        if asset['category'] == 'Gold/Jewelry':
            # Gold valuation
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
            val_gold += current_val

    total_portfolio = val_equity + val_debt + val_gold + val_cash

    if total_portfolio == 0:
        st.warning("⚠️ **Portfolio Empty:** You have no recorded savings or gold assets in the database to rebalance.")
        st.info("Log deposits inside the Savings Tracker or seed mock datasets from the Dashboard page to check the robo-advisor!")
        return

    # Calculate actual allocation percentages
    pct_equity = (val_equity / total_portfolio) * 100.0
    pct_debt = (val_debt / total_portfolio) * 100.0
    pct_gold = (val_gold / total_portfolio) * 100.0
    pct_cash = (val_cash / total_portfolio) * 100.0

    st.subheader("📊 Portfolio Allocations & Targets")
    
    col_ui1, col_ui2 = st.columns([1.1, 2])

    with col_ui1:
        st.markdown("**Select Allocation Profile**")
        profile = st.radio(
            "Target Risk Profile",
            ["Conservative (20% Equity, 50% Debt, 15% Gold, 15% Cash)",
             "Balanced (50% Equity, 30% Debt, 10% Gold, 10% Cash)",
             "Aggressive (75% Equity, 15% Debt, 5% Gold, 5% Cash)",
             "Custom Target Allocation"],
            index=1
        )
        
        # Pre-fill targets based on profiles
        if "Conservative" in profile:
            t_equity, t_debt, t_gold, t_cash = 20.0, 50.0, 15.0, 15.0
        elif "Balanced" in profile:
            t_equity, t_debt, t_gold, t_cash = 50.0, 30.0, 10.0, 10.0
        elif "Aggressive" in profile:
            t_equity, t_debt, t_gold, t_cash = 75.0, 15.0, 5.0, 5.0
        else:
            # Custom sliders
            t_equity = st.slider("Target Equity (%)", 0, 100, 50, step=5)
            t_debt = st.slider("Target Debt (%)", 0, 100 - t_equity, 30, step=5)
            t_gold = st.slider("Target Gold (%)", 0, 100 - t_equity - t_debt, 10, step=5)
            t_cash = 100 - t_equity - t_debt - t_gold
            st.write(f"**Target Cash (Auto-balanced):** `{t_cash}%`")
            
        sum_targets = t_equity + t_debt + t_gold + t_cash
        if abs(sum_targets - 100.0) > 0.01:
            st.error("Error: Target allocation total must sum to exactly 100%. Adjust sliders.")
            return

    with col_ui2:
        # Calculate targets in values
        target_val_equity = total_portfolio * (t_equity / 100.0)
        target_val_debt = total_portfolio * (t_debt / 100.0)
        target_val_gold = total_portfolio * (t_gold / 100.0)
        target_val_cash = total_portfolio * (t_cash / 100.0)
        
        # Calculate drifts in value
        drift_equity = val_equity - target_val_equity
        drift_debt = val_debt - target_val_debt
        drift_gold = val_gold - target_val_gold
        drift_cash = val_cash - target_val_cash

        # Comparison table
        rebal_data = [
            {"Asset Class": "Equity", "Actual %": f"{pct_equity:.1f}%", "Target %": f"{t_equity:.1f}%", "Actual Value": val_equity, "Target Value": target_val_equity, "Drift Value": drift_equity},
            {"Asset Class": "Debt", "Actual %": f"{pct_debt:.1f}%", "Target %": f"{t_debt:.1f}%", "Actual Value": val_debt, "Target Value": target_val_debt, "Drift Value": drift_debt},
            {"Asset Class": "Gold", "Actual %": f"{pct_gold:.1f}%", "Target %": f"{t_gold:.1f}%", "Actual Value": val_gold, "Target Value": target_val_gold, "Drift Value": drift_gold},
            {"Asset Class": "Cash", "Actual %": f"{pct_cash:.1f}%", "Target %": f"{t_cash:.1f}%", "Actual Value": val_cash, "Target Value": target_val_cash, "Drift Value": drift_cash}
        ]
        
        st.markdown("#### Allocation Summary Comparison")
        df_rebal = pd.DataFrame(rebal_data)
        st.dataframe(
            df_rebal[['Asset Class', 'Actual %', 'Target %', 'Actual Value', 'Target Value']].style.format({
                'Actual Value': '₹{:,.2f}',
                'Target Value': '₹{:,.2f}'
            }),
            use_container_width=True,
            hide_index=True
        )

        st.metric("Total Portfolio Asset Value", f"₹{total_portfolio:,.2f}")

    # Plotly Double-Bar comparison
    st.markdown("<br>", unsafe_allow_html=True)
    fig = go.Figure()
    
    classes = ["Equity", "Debt", "Gold", "Cash"]
    fig.add_trace(go.Bar(
        name="Actual Allocations",
        x=classes,
        y=[val_equity, val_debt, val_gold, val_cash],
        marker_color="#6366F1"
    ))
    fig.add_trace(go.Bar(
        name="Target Allocations",
        x=classes,
        y=[target_val_equity, target_val_debt, target_val_gold, target_val_cash],
        marker_color="#10B981"
    ))
    
    fig.update_layout(
        barmode='group',
        title="Comparison: Actual vs Target Portfolio Allocation Value",
        height=280,
        margin=dict(l=10, r=10, t=40, b=10)
    )
    st.plotly_chart(style_plotly_chart(fig), use_container_width=True)

    # --- 3. REBALANCING RECOMMENDATIONS ---
    st.markdown("<br><hr>", unsafe_allow_html=True)
    st.subheader("📉 Robo-Advisor Rebalancing Instructions")

    actions = []
    
    # Analyze drifts to give trade order suggestions
    for asset in rebal_data:
        drift = asset['Drift Value']
        name = asset['Asset Class']
        if abs(drift) > (total_portfolio * 0.015): # Trigger action if drift is > 1.5% of total portfolio
            if drift > 0:
                actions.append(f"🔴 **SELL** surplus in **{name}**: **₹{drift:,.2f}** (Over-allocated by {abs(drift/total_portfolio*100):.1f}%)")
            else:
                actions.append(f"🟢 **BUY / ALLOCATE** to **{name}**: **₹{abs(drift):,.2f}** (Under-allocated by {abs(drift/total_portfolio*100):.1f}%)")

    if not actions:
        st.success("✅ **Balanced Portfolio:** Your actual asset allocations match your target limits closely (within 1.5% drift thresholds). No rebalancing trades needed!")
    else:
        st.warning("⚠️ **Rebalancing Required:** Your portfolio allocation has drifted. Execute the trade recommendations below to restore target balances:")
        for act in actions:
            st.markdown(f"- {act}")

    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown("""
    <div style="background-color: rgba(99, 102, 241, 0.06); border: 1px solid rgba(99, 102, 241, 0.15); border-radius: 8px; padding: 15px; font-size: 0.85rem; color: #9CA3AF;">
        💡 <strong>Rebalancing Tip:</strong> Rebalancing forces you to buy low (allocating more to underperforming assets) and sell high (taking profits from overperforming assets), which is a key strategy to lock in returns and manage risk over long time horizons.
    </div>
    """, unsafe_allow_html=True)
