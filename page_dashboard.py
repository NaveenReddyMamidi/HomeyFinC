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

    # Calculate metrics
    today = date.today()
    this_month_start = date(today.year, today.month, 1)
    
    # Filter expenses this month
    monthly_expenses = [float(e['amount']) for e in expenses if e['expense_date'] >= this_month_start]
    total_monthly_expenses = sum(monthly_expenses)
    
    # Filter savings this month
    monthly_savings = [float(s['amount']) for s in savings if s['savings_date'] >= this_month_start]
    total_monthly_savings = sum(monthly_savings)

    # Total savings overall
    total_savings_overall = sum([float(s['amount']) for s in savings])

    # Savings Rate: Savings / (Savings + Expenses)
    total_flow = total_monthly_savings + total_monthly_expenses
    savings_rate = (total_monthly_savings / total_flow * 100) if total_flow > 0 else 0.0

    # Pending Bills
    pending_bills = [b for b in bills if b['status'] == 'Pending']
    pending_bills_count = len(pending_bills)
    pending_bills_amount = sum([float(b['amount']) for b in pending_bills])

    # Display KPI Cards
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.markdown('<div class="metric-card">', unsafe_allow_html=True)
        st.metric(
            label="Expenses (This Month)", 
            value=f"₹{total_monthly_expenses:,.2f}",
            delta="- This month"
        )
        st.markdown('</div>', unsafe_allow_html=True)
        
    with col2:
        st.markdown('<div class="metric-card">', unsafe_allow_html=True)
        st.metric(
            label="Savings (This Month)", 
            value=f"₹{total_monthly_savings:,.2f}",
            delta="+ This month",
            delta_color="normal"
        )
        st.markdown('</div>', unsafe_allow_html=True)
        
    with col3:
        st.markdown('<div class="metric-card">', unsafe_allow_html=True)
        st.metric(
            label="Savings Rate (This Month)", 
            value=f"{savings_rate:.1f}%",
            delta="Target: >20%"
        )
        st.markdown('</div>', unsafe_allow_html=True)
        
    with col4:
        # Check if overdue exists
        overdue_bills = [b for b in pending_bills if b['due_date'] < today]
        overdue_tag = "🔴 Overdue!" if overdue_bills else "Upcoming Dues"
        
        st.markdown('<div class="metric-card">', unsafe_allow_html=True)
        st.metric(
            label=f"Pending Bills ({overdue_tag})", 
            value=f"{pending_bills_count} bills",
            delta=f"₹{pending_bills_amount:,.2f} total"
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
