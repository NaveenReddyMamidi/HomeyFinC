import streamlit as st
import pandas as pd
from datetime import datetime, date
import db_manager

def render_savings():
    st.title("💰 Savings & Financial Goals")
    st.markdown("---")

    user_id = st.session_state['user_id']

    SAVINGS_CATEGORIES = ["Savings Account", "Mutual Funds", "Stocks", "Retirement", "Crypto", "Cash"]

    tab1, tab2, tab3 = st.tabs(["💵 Record Contributions", "🎯 Savings Goals & Milestones", "👧 Sukanya Samriddhi Yojana (SSY)"])

    # --- TAB 1: RECORD CONTRIBUTIONS ---
    with tab1:
        col1, col2 = st.columns([1, 2])
        
        with col1:
            st.subheader("Add Savings Deposit")
            sav_date = st.date_input("Deposit Date", value=date.today())
            amount = st.number_input("Amount (₹)", min_value=0.01, step=50.0, format="%.2f")
            
            # Load user savings categories dynamically from history
            db_cats = db_manager.get_user_savings_categories(user_id)
            default_cats = ["Savings Account", "Mutual Funds", "Stocks", "Retirement", "Crypto", "Cash", "Provident Fund (PF)", "Sukanya Samriddhi Yojana (SSY)", "Public Provident Fund (PPF)", "Fixed/Recurring Deposit"]
            all_cats = sorted(list(set(default_cats + db_cats)))
            
            category_selection = st.selectbox("Account Type", all_cats + ["+ Add Custom Category..."])
            
            category = category_selection
            if category_selection == "+ Add Custom Category...":
                custom_category_input = st.text_input("Enter Custom Category Name", placeholder="e.g. Gold")
                category = custom_category_input.strip()
                
            description = st.text_input("Description / Notes", placeholder="e.g. Monthly stock portfolio allocation")
            submit_btn = st.button("Record Savings", type="primary", use_container_width=True)
            
            if submit_btn:
                if not category:
                    st.error("Please specify a savings type.")
                elif amount > 0:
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

    # --- TAB 3: SUKANYA SAMRIDDHI YOJANA (SSY) ---
    with tab3:
        ssy_accounts = db_manager.get_ssy_accounts(user_id)
        
        if not ssy_accounts:
            # Setup new account
            st.subheader("👧 Setup Sukanya Samriddhi Yojana (SSY) Account")
            st.markdown("""
            The **Sukanya Samriddhi Yojana** is a government-backed savings scheme in India for the benefit of girl children.
            - **Eligibility**: Opened in the name of a girl child below 10 years of age.
            - **Deposit Term**: 15 years from account opening.
            - **Maturity**: 21 years from account opening.
            - **Current Interest Rate**: **8.2% p.a.** (compounded annually).
            """)
            
            setup_col1, setup_col2 = st.columns([1, 1])
            with setup_col1:
                with st.form("ssy_setup_form"):
                    child_name = st.text_input("Girl Child's Name", placeholder="e.g. Aaradhya Reddy")
                    child_dob = st.date_input("Child's Date of Birth", value=date.today() - pd.Timedelta(days=365*5))
                    opening_date = st.date_input("Account Opening Date", value=date.today())
                    initial_bal = st.number_input("Initial Balance (₹)", min_value=250.0, max_value=150000.0, value=250.0, step=500.0)
                    
                    submit_setup = st.form_submit_button("Register SSY Account", type="primary")
                    
                    if submit_setup:
                        # Validate child age at opening date (must be <= 10 years)
                        age_at_opening = (opening_date - child_dob).days / 365.25
                        if age_at_opening < 0:
                            st.error("Account opening date cannot be before the child's date of birth.")
                        elif age_at_opening > 10.0:
                            st.error(f"Eligibility Error: Child's age at opening was {age_at_opening:.1f} years. SSY accounts can only be opened for girl children under 10 years of age.")
                        elif len(child_name.strip()) == 0:
                            st.error("Please enter the child's name.")
                        else:
                            try:
                                db_manager.add_ssy_account(user_id, child_name, child_dob, opening_date, initial_bal)
                                st.success(f"SSY Account registered for {child_name}!")
                                st.toast("SSY Account created!", icon="👧")
                                st.rerun()
                            except Exception as e:
                                st.error(f"Error registering SSY account: {e}")
            with setup_col2:
                st.markdown("<div style='height: 40px;'></div>", unsafe_allow_html=True)
                st.info("💡 **Note**: As per government guidelines, a family can open a maximum of two SSY accounts (one for each girl child).")
        else:
            # Active accounts dashboard
            for ssy_idx, account in enumerate(ssy_accounts):
                ssy_id = account['id']
                child_name = account['child_name']
                child_dob = account['child_dob']
                opening_date = account['opening_date']
                current_balance = float(account['current_balance'])
                
                if isinstance(child_dob, str):
                    child_dob = datetime.strptime(child_dob, "%Y-%m-%d").date()
                if isinstance(opening_date, str):
                    opening_date = datetime.strptime(opening_date, "%Y-%m-%d").date()
                    
                today_dt = date.today()
                
                # Calculations
                child_age = (today_dt - child_dob).days / 365.25
                years_since_opening = (today_dt - opening_date).days / 365.25
                deposit_years_left = max(0.0, 15.0 - years_since_opening)
                maturity_years_left = max(0.0, 21.0 - years_since_opening)
                
                st.markdown(f"""
                <div style='background-color: #171E2E; padding: 18px; border-radius: 10px; border: 1px solid rgba(99, 102, 241, 0.15); margin-bottom: 20px;'>
                    <h3 style='color: #F3F4F6; margin-top: 0px;'>👧 SSY Account: {child_name}</h3>
                    <p style='color: #9CA3AF; font-size: 0.9rem; margin-top: -5px;'>Opened on {opening_date} | Child DOB: {child_dob}</p>
                </div>
                """, unsafe_allow_html=True)
                
                # Cards row
                card_col1, card_col2, card_col3, card_col4 = st.columns(4)
                card_col1.metric("Current SSY Balance", f"₹{current_balance:,.2f}")
                card_col2.metric("Child's Current Age", f"{child_age:.1f} Years")
                card_col3.metric("Deposit Years Left", f"{deposit_years_left:.1f} Years", help="Deposits are permitted for 15 years from account opening.")
                card_col4.metric("Maturity Years Left", f"{maturity_years_left:.1f} Years", help="SSY accounts mature after 21 years from account opening.")
                
                st.markdown("<br>", unsafe_allow_html=True)
                
                # Operations row
                op_col1, op_col2 = st.columns([1, 2])
                
                with op_col1:
                    st.markdown("#### Record SSY Deposit")
                    with st.form(f"ssy_deposit_form_{ssy_id}"):
                        deposit_amt = st.number_input("Deposit Amount (₹)", min_value=250.0, max_value=150000.0, value=1000.0, step=500.0)
                        dep_date = st.date_input("Deposit Date", value=date.today())
                        submit_dep = st.form_submit_button("Record Deposit", type="primary")
                        
                        if submit_dep:
                            try:
                                db_manager.record_ssy_deposit(user_id, ssy_id, deposit_amt, dep_date)
                                st.success(f"Recorded ₹{deposit_amt:,.2f} deposit for {child_name}!")
                                st.toast("SSY Deposit recorded!", icon="👧")
                                st.rerun()
                            except Exception as e:
                                st.error(str(e))
                                
                    st.markdown("<div style='height: 20px;'></div>", unsafe_allow_html=True)
                    if st.button("Delete SSY Account Record", key=f"del_ssy_{ssy_id}", type="secondary", use_container_width=True):
                        db_manager.delete_ssy_account(user_id, ssy_id)
                        st.toast("SSY Account deleted!", icon="🗑️")
                        st.rerun()
                        
                with op_col2:
                    st.markdown("#### 📈 21-Year Compound Projection Simulator")
                    st.caption("Simulates the growth of this SSY account at the government rate of **8.2% p.a.** compounded annually.")
                    
                    sim_annual_deposit = st.number_input(
                        "Simulated Annual Deposit (₹)", 
                        min_value=250.0, 
                        max_value=150000.0, 
                        value=50000.0, 
                        step=5000.0,
                        key=f"sim_dep_input_{ssy_id}"
                    )
                    
                    # Compute compounding projections
                    import plotly.express as px
                    
                    r = 0.082  # 8.2% interest
                    bal = current_balance
                    records = []
                    
                    # Get elapsed years (integer part)
                    elapsed_years = int(years_since_opening)
                    
                    for yr in range(1, 22):
                        # Year description from opening
                        yr_date = opening_date.year + yr
                        
                        # Deposits are made only for first 15 years
                        dep = sim_annual_deposit if yr <= 15 else 0.0
                        
                        # Compounding math: (balance + deposit) * (1 + interest)
                        interest_earned = (bal + dep) * r
                        bal = (bal + dep) * (1 + r)
                        
                        status = "Deposit & Compounding" if yr <= 15 else "Compounding Only"
                        
                        records.append({
                            "Year": yr,
                            "Calendar Year": yr_date,
                            "Deposit (₹)": dep,
                            "Interest Earned (₹)": interest_earned,
                            "Projected Balance (₹)": bal,
                            "Status": status
                        })
                        
                    df_proj = pd.DataFrame(records)
                    
                    # Plot
                    fig_ssy = px.area(
                        df_proj, 
                        x="Year", 
                        y="Projected Balance (₹)",
                        title=f"Maturity Value Projection: ₹{bal:,.2f}",
                        hover_data=["Calendar Year", "Deposit (₹)", "Interest Earned (₹)"],
                        color_discrete_sequence=["#6366F1"]
                    )
                    
                    # Apply custom plotly dark-theme styling
                    fig_ssy.update_layout(
                        paper_bgcolor='rgba(0,0,0,0)',
                        plot_bgcolor='rgba(0,0,0,0)',
                        font=dict(color='#F3F4F6'),
                        height=250,
                        margin=dict(l=10, r=10, t=35, b=10)
                    )
                    st.plotly_chart(fig_ssy, use_container_width=True)
                    
                    with st.expander("👁️ View Year-by-Year Growth Table"):
                        st.dataframe(
                            df_proj.style.format({
                                "Deposit (₹)": "₹{:,.2f}",
                                "Interest Earned (₹)": "₹{:,.2f}",
                                "Projected Balance (₹)": "₹{:,.2f}"
                            }),
                            use_container_width=True,
                            hide_index=True
                        )
                
                if ssy_idx < len(ssy_accounts) - 1:
                    st.markdown("<br><hr style='border-color: rgba(255,255,255,0.08);'><br>", unsafe_allow_html=True)
