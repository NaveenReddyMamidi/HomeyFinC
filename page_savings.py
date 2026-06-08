import streamlit as st
import pandas as pd
from datetime import datetime, date
import db_manager

def render_savings():
    st.title("💰 Savings & Financial Goals")
    st.markdown("---")

    user_id = st.session_state['user_id']

    SAVINGS_CATEGORIES = ["Savings Account", "Mutual Funds", "Stocks", "Retirement", "Crypto", "Cash"]

    tab1, tab2 = st.tabs(["💵 Record Contributions", "🎯 Savings Goals & Milestones"])

    # --- TAB 1: RECORD CONTRIBUTIONS ---
    with tab1:
        col1, col2 = st.columns([1, 2])
        
        with col1:
            st.subheader("Add Savings Deposit")
            with st.form("savings_form", clear_on_submit=True):
                sav_date = st.date_input("Deposit Date", value=date.today())
                amount = st.number_input("Amount (₹)", min_value=0.01, step=50.0, format="%.2f")
                category = st.selectbox("Account Type", SAVINGS_CATEGORIES)
                description = st.text_input("Description / Notes", placeholder="e.g. Monthly stock portfolio allocation")
                
                submit_btn = st.form_submit_button("Record Savings", type="primary")
                
                if submit_btn:
                    if amount > 0:
                        try:
                            db_manager.add_saving(user_id, sav_date, amount, category, description)
                            st.success(f"Recorded savings: ₹{amount:.2f} to {category}!")
                            st.toast("Savings recorded!", icon="💵")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Error saving contribution: {e}")
                    else:
                        st.error("Please enter an amount greater than zero.")
                        
        with col2:
            st.subheader("Savings Deposit Logs")
            
            # Date filters
            f_col1, f_col2 = st.columns(2)
            with f_col1:
                start_date = st.date_input("From Date", value=date.today() - pd.Timedelta(days=90))
            with f_col2:
                end_date = st.date_input("To Date", value=date.today())
                
            savings_data = db_manager.get_savings(user_id, start_date, end_date)
            
            if not savings_data:
                st.info("No savings contributions recorded in this date range.")
            else:
                df_sav = pd.DataFrame(savings_data)
                df_sav['savings_date'] = pd.to_datetime(df_sav['savings_date']).dt.date
                
                df_formatted = df_sav[['id', 'savings_date', 'amount', 'category', 'description']].copy()
                df_formatted.columns = ['ID', 'Date', 'Amount (₹)', 'Account Type', 'Description']
                
                st.dataframe(
                    df_formatted,
                    use_container_width=True,
                    hide_index=True,
                    column_config={"Amount (₹)": st.column_config.NumberColumn(format="₹%.2f")}
                )
                
                total_sav_filtered = df_sav['amount'].astype(float).sum()
                st.write(f"**Total Saved in Filter Range:** `₹{total_sav_filtered:,.2f}`")

                # Deletion section
                st.markdown("<br>", unsafe_allow_html=True)
                st.markdown("---")
                st.markdown("#### Delete a Deposit")
                del_col1, del_col2 = st.columns([2, 1])
                
                with del_col1:
                    options_list = []
                    for sav in savings_data[:20]: # show top 20
                        options_list.append(
                            (sav['id'], f"ID: {sav['id']} | {sav['savings_date']} | ₹{float(sav['amount']):.2f} | {sav['category']}")
                        )
                    sav_to_delete = st.selectbox(
                        "Select savings deposit to remove",
                        options=options_list,
                        format_func=lambda x: x[1] if x else "Select..."
                    )
                with del_col2:
                    st.markdown("<div style='height: 28px;'></div>", unsafe_allow_html=True)
                    delete_btn = st.button("Delete Deposit", type="secondary")
                    if delete_btn and sav_to_delete:
                        db_manager.delete_saving(user_id, sav_to_delete[0])
                        st.success("Deleted savings record successfully!")
                        st.toast("Deposit record deleted!", icon="🗑️")
                        st.rerun()

    # --- TAB 2: SAVINGS GOALS & MILESTONES ---
    with tab2:
        st.subheader("Manage Savings Goals")
        
        goal_col1, goal_col2 = st.columns([1, 2])
        
        # Add New Goal
        with goal_col1:
            st.markdown("#### Create New Goal")
            with st.form("goal_form", clear_on_submit=True):
                goal_name = st.text_input("Goal Name", placeholder="e.g. Home Downpayment")
                target_amount = st.number_input("Target Amount (₹)", min_value=1.0, step=500.0, format="%.2f")
                target_date = st.date_input("Target Date", value=date.today() + pd.Timedelta(days=365))
                initial_saved = st.number_input("Current Saved Amount (₹)", min_value=0.0, step=100.0, format="%.2f")
                
                goal_submit = st.form_submit_button("Create Goal", type="primary")
                
                if goal_submit:
                    if len(goal_name.strip()) > 0 and target_amount > 0:
                        try:
                            db_manager.add_savings_goal(user_id, goal_name, target_amount, target_date, initial_saved)
                            st.success(f"Goal '{goal_name}' created successfully!")
                            st.toast("Goal created!", icon="🎯")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Error creating goal: {e}")
                    else:
                        st.error("Please enter a valid goal name and target amount.")

        # Goal Progress Board
        with goal_col2:
            st.markdown("#### Active Goals Progress")
            goals = db_manager.get_savings_goals(user_id)
            
            if not goals:
                st.info("No savings goals established yet. Create one on the left to start tracking!")
            else:
                today_dt = date.today()
                
                for idx, goal in enumerate(goals):
                    goal_id = goal['id']
                    name = goal['goal_name']
                    target = float(goal['target_amount'])
                    current = float(goal['current_amount'])
                    t_date = goal['target_date']
                    
                    # Ensure t_date is a date object
                    if isinstance(t_date, str):
                        t_date = datetime.strptime(t_date, "%Y-%m-%d").date()

                    # Calculations
                    percent = min(100.0, (current / target * 100)) if target > 0 else 0
                    days_left = (t_date - today_dt).days
                    months_left = days_left / 30.4375
                    
                    st.markdown(f"""
                    <div style='background-color: #171E2E; padding: 15px; border-radius: 8px; border: 1px solid rgba(255,255,255,0.05); margin-bottom: 15px;'>
                        <div style='display: flex; justify-content: space-between; align-items: center;'>
                            <strong style='font-size: 1.1rem; color: #F3F4F6;'>🎯 {name}</strong>
                            <span style='color: #10B981; font-weight: bold;'>{percent:.1f}%</span>
                        </div>
                        <div style='margin-top: 5px; color: #9CA3AF; font-size: 0.9rem;'>
                            Target: <strong>₹{target:,.2f}</strong> by {t_date} ({days_left} days left)
                        </div>
                        <div style='margin-top: 5px; color: #F3F4F6; font-size: 0.9rem;'>
                            Saved so far: <strong>₹{current:,.2f}</strong>
                        </div>
                    </div>
                    """, unsafe_allow_html=True)
                    
                    st.progress(percent / 100.0)

                    # Dynamic Insights
                    if current < target:
                        if months_left > 0:
                            req_monthly = (target - current) / months_left
                            st.caption(f"💡 Save **₹{req_monthly:,.2f}/month** to hit this target.")
                        else:
                            st.caption("🚨 **Goal past due date!** Update target date or deposit savings.")
                    else:
                        st.success("🎉 **Goal achieved!** Phenomenal job!")

                    # Edit Progress & Delete layout
                    edit_col, del_col = st.columns([3, 1])
                    with edit_col:
                        new_amt = st.number_input(
                            f"Update saved amount for {name} (₹)",
                            min_value=0.0,
                            max_value=target * 2.0,
                            value=current,
                            key=f"goal_amt_{goal_id}",
                            step=100.0
                        )
                        if new_amt != current:
                            db_manager.update_savings_goal_progress(user_id, goal_id, new_amt)
                            st.toast("Goal progress updated!", icon="✏️")
                            st.rerun()
                    with del_col:
                        st.markdown("<div style='height: 28px;'></div>", unsafe_allow_html=True)
                        if st.button("Delete", key=f"del_goal_{goal_id}", type="secondary"):
                            db_manager.delete_savings_goal(user_id, goal_id)
                            st.toast("Goal deleted!", icon="🗑️")
                            st.rerun()
                    
                    if idx < len(goals) - 1:
                        st.markdown("<br>", unsafe_allow_html=True)
