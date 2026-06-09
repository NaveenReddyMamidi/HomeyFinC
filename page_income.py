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

def render_split_progress(label, actual, budget):
    pct = (actual / budget * 100) if budget > 0 else 0.0
    
    if label == "Needs":
        # Needs should ideally be <= 50%
        bar_color = "#10B981" if pct <= 100 else "#EF4444"
        text_color = "#10B981" if pct <= 100 else "#EF4444"
        status_text = "Good" if pct <= 100 else "Over Budget"
    elif label == "Wants":
        # Wants should ideally be <= 30%
        bar_color = "#F59E0B" if pct <= 100 else "#EF4444"
        text_color = "#F59E0B" if pct <= 100 else "#EF4444"
        status_text = "Good" if pct <= 100 else "Overspent"
    else: # Savings
        # Savings should ideally be >= 20%
        # So we want actual to meet or exceed budget
        bar_color = "#10B981" if pct >= 100 else "#F59E0B"
        text_color = "#10B981" if pct >= 100 else "#F59E0B"
        status_text = "Target Met" if pct >= 100 else "Increase Savings"

    width_pct = min(100.0, pct)

    st.markdown(f"""
    <div style="background: rgba(23, 30, 46, 0.85); border: 1px solid rgba(255, 255, 255, 0.05); border-radius: 12px; padding: 18px; margin-bottom: 15px; box-shadow: 0 4px 15px rgba(0,0,0,0.15);">
        <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px;">
            <div>
                <span style="font-weight: 700; font-size: 1.1rem; color: #F3F4F6;">{label} (Target: {budget:,.0f})</span>
                <span style="margin-left: 8px; font-size: 0.8rem; font-weight: 600; padding: 2px 6px; border-radius: 4px; background: rgba(255,255,255,0.05); color: {text_color};">
                    {status_text}
                </span>
            </div>
            <div style="text-align: right;">
                <span style="font-size: 0.95rem; color: #F3F4F6; font-weight: 600;">Actual: ₹{actual:,.2f}</span>
                <span style="font-size: 0.85rem; color: #9CA3AF;"> ({pct:.1f}% of target)</span>
            </div>
        </div>
        <div style="background: rgba(255, 255, 255, 0.05); border-radius: 9999px; height: 10px; overflow: hidden; width: 100%;">
            <div style="background: {bar_color}; width: {width_pct}%; height: 100%; border-radius: 9999px; transition: width 0.5s ease-in-out;"></div>
        </div>
    </div>
    """, unsafe_allow_html=True)

def render_income():
    st.title("💵 Income Tracker & Salary Splitter")
    st.markdown("---")

    user_id = st.session_state['user_id']

    tab1, tab2 = st.tabs(["💰 Income Ledger", "⚖️ Salary Splitter (50/30/20)"])

    # ==================== TAB 1: INCOME LEDGER ====================
    with tab1:
        col1, col2 = st.columns([1, 2])

        with col1:
            st.subheader("Add Income Source")
            inc_date = st.date_input("Date Received", value=date.today())
            amount = st.number_input("Amount (₹)", min_value=1.0, step=500.0, format="%.2f")

            db_sources = db_manager.get_user_income_sources(user_id)
            default_sources = ["Salary", "Dividend", "Interest", "Freelance", "Rental Income", "Gifts/Other"]
            all_sources = sorted(list(set(default_sources + db_sources)))

            source_selection = st.selectbox("Income Type", all_sources + ["+ Add Custom Source..."])
            source = source_selection
            if source_selection == "+ Add Custom Source...":
                custom_src = st.text_input("Enter Custom Source Name", placeholder="e.g. Business Profits")
                source = custom_src.strip()

            description = st.text_input("Description / Notes", placeholder="e.g. Monthly salary payout")

            submit_btn = st.button("Record Income", type="primary", use_container_width=True)
            if submit_btn:
                if not source:
                    st.error("Please specify an income source.")
                elif amount > 0:
                    try:
                        db_manager.add_income(user_id, inc_date, amount, source, description)
                        st.success(f"Recorded income: ₹{amount:.2f} from {source}!")
                        st.toast("Income added successfully!", icon="💵")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Error saving income: {e}")
                else:
                    st.error("Please enter a valid income amount.")

        with col2:
            st.subheader("Income Log History")
            
            # Date filters
            f_col1, f_col2 = st.columns(2)
            with f_col1:
                start_date = st.date_input("Start Date", value=date.today() - pd.Timedelta(days=90))
            with f_col2:
                end_date = st.date_input("End Date", value=date.today())

            income_data = db_manager.get_income(user_id, start_date, end_date)

            if not income_data:
                st.info("No income records found for the selected date range.")
            else:
                df_inc = pd.DataFrame(income_data)
                df_inc['income_date'] = pd.to_datetime(df_inc['income_date']).dt.date
                df_formatted = df_inc[['id', 'income_date', 'amount', 'source', 'description']].copy()
                df_formatted.columns = ['ID', 'Date', 'Amount (₹)', 'Source', 'Description']

                st.dataframe(
                    df_formatted,
                    use_container_width=True,
                    hide_index=True,
                    column_config={"Amount (₹)": st.column_config.NumberColumn(format="₹%.2f")}
                )

                total_inc_filtered = df_inc['amount'].astype(float).sum()
                st.write(f"**Total Income in Filter Range:** `₹{total_inc_filtered:,.2f}`")

                # Deletion
                st.markdown("<br>", unsafe_allow_html=True)
                st.markdown("---")
                st.markdown("#### Delete an Income Record")
                del_col1, del_col2 = st.columns([2, 1])

                with del_col1:
                    options_list = []
                    for inc in income_data[:20]: # show top 20
                        options_list.append(
                            (inc['id'], f"ID: {inc['id']} | {inc['income_date']} | ₹{float(inc['amount']):.2f} | {inc['source']}")
                        )
                    inc_to_delete = st.selectbox(
                        "Select income record to remove",
                        options=options_list,
                        format_func=lambda x: x[1] if x else "Select..."
                    )
                with del_col2:
                    st.markdown("<div style='height: 28px;'></div>", unsafe_allow_html=True)
                    delete_btn = st.button("Delete Record", type="secondary", use_container_width=True)
                    if delete_btn and inc_to_delete:
                        try:
                            db_manager.delete_income(user_id, inc_to_delete[0])
                            st.success("Deleted income record successfully!")
                            st.toast("Income record deleted!", icon="🗑️")
                            st.rerun()
                        except Exception as e:
                            st.error(str(e))

    # ==================== TAB 2: SALARY SPLITTER ====================
    with tab2:
        st.subheader("50 / 30 / 20 Budget Allocator")
        st.markdown("""
        The **50/30/20 Rule** is a popular budgeting guideline to split income:
        - **50% Needs**: Essential bills, rent, groceries, EMIs, insurances.
        - **30% Wants**: Shopping, dining out, movie tickets, travel.
        - **20% Savings**: Savings deposits, mutual funds, stocks, PPF.
        """)

        # Fetch current month's income, expenses, and savings
        today = date.today()
        month_start = date(today.year, today.month, 1)

        # 1. Total income this month
        current_month_income = db_manager.get_income(user_id, start_date=month_start)
        total_income = sum(float(i['amount']) for i in current_month_income) if current_month_income else 0.0

        if total_income == 0:
            st.info("⚠️ No income recorded for this calendar month. Add your salary or income on the first tab to check splitter ratios!")
            # Provide input to test simulation
            sim_income = st.number_input("Or enter a simulated monthly salary for testing (₹)", min_value=0.0, value=100000.0, step=5000.0)
            total_income = sim_income

        # Define targets
        target_needs = total_income * 0.50
        target_wants = total_income * 0.30
        target_savings = total_income * 0.20

        # 2. Get actuals this month
        actual_expenses = db_manager.get_expenses(user_id, start_date=month_start)
        actual_savings_list = db_manager.get_savings(user_id, start_date=month_start)

        # Group expenses into Needs vs. Wants
        # Needs: Rent/Utilities, Home Loan/EMI, Insurance
        # Wants: Food, Shopping, Entertainment, Travel, Healthcare, Miscellaneous, Custom
        actual_needs_exp = 0.0
        actual_wants_exp = 0.0
        
        needs_categories = ["Rent/Utilities", "Home Loan/EMI", "Insurance"]
        
        for exp in actual_expenses:
            cat = exp['category']
            amt = float(exp['amount'])
            if cat in needs_categories:
                actual_needs_exp += amt
            else:
                actual_wants_exp += amt

        # Actual savings sum
        actual_savings_sum = sum(float(s['amount']) for s in actual_savings_list) if actual_savings_list else 0.0

        # Visual Split Cards
        col_s1, col_s2, col_s3 = st.columns(3)
        col_s1.metric("Needs Budget (50%)", f"₹{target_needs:,.2f}", f"Actual: ₹{actual_needs_exp:,.2f}")
        col_s2.metric("Wants Budget (30%)", f"₹{target_wants:,.2f}", f"Actual: ₹{actual_wants_exp:,.2f}")
        col_s3.metric("Savings Budget (20%)", f"₹{target_savings:,.2f}", f"Actual: ₹{actual_savings_sum:,.2f}")

        st.markdown("<br>", unsafe_allow_html=True)
        st.subheader("📊 Target vs. Actual Utilization Ratios")

        render_split_progress("Needs", actual_needs_exp, target_needs)
        render_split_progress("Wants", actual_wants_exp, target_wants)
        render_split_progress("Savings", actual_savings_sum, target_savings)

        # Plotly chart side-by-side
        fig = go.Figure()
        categories = ['Needs (50%)', 'Wants (30%)', 'Savings (20%)']
        
        fig.add_trace(go.Bar(
            name='Target Allocation',
            x=categories,
            y=[target_needs, target_wants, target_savings],
            marker_color='#6366F1'
        ))
        
        fig.add_trace(go.Bar(
            name='Actual Spending/Savings',
            x=categories,
            y=[actual_needs_exp, actual_wants_exp, actual_savings_sum],
            marker_color='#10B981'
        ))

        fig.update_layout(
            barmode='group',
            title='50/30/20 Rule: Target vs Actual Allocation',
            height=300,
            margin=dict(l=10, r=10, t=40, b=10)
        )
        st.plotly_chart(style_plotly_chart(fig), use_container_width=True)
