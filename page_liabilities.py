import streamlit as st
import pandas as pd
from datetime import datetime, date
import db_manager

def render_liabilities():
    st.title("💸 Loans & Liabilities Tracker")
    st.markdown("---")

    user_id = st.session_state['user_id']
    
    tab1, tab2, tab3 = st.tabs(["🏠 Loans & Mortgages", "💳 Credit Cards", "🛡️ Insurance Policies"])

    # --- TAB 1: LOAN TRACKER ---
    with tab1:
        col1, col2 = st.columns([1, 2])
        
        # Add new Loan Form
        with col1:
            st.subheader("Add New Loan")
            with st.form("loan_form", clear_on_submit=True):
                loan_name = st.text_input("Loan Name", placeholder="e.g. SBI Home Loan")
                principal_amt = st.number_input("Original Principal Amount (₹)", min_value=1000.0, step=10000.0, format="%.2f")
                interest_rate = st.number_input("Interest Rate (% per annum)", min_value=0.1, max_value=40.0, value=8.5, step=0.1, format="%.2f")
                monthly_emi = st.number_input("Monthly EMI (₹)", min_value=10.0, step=500.0, format="%.2f")
                outstanding_amt = st.number_input("Home Loan Left / Outstanding (₹)", min_value=0.0, step=10000.0, format="%.2f")
                years_left = st.number_input("Years Remaining", min_value=0.1, max_value=40.0, value=15.0, step=0.5, format="%.1f")
                start_date = st.date_input("Start Date", value=date.today() - pd.Timedelta(days=365))
                
                submit_btn = st.form_submit_button("Record Loan Account", type="primary")
                
                if submit_btn:
                    if len(loan_name.strip()) > 0 and principal_amt > 0:
                        try:
                            # Default outstanding to principal if not defined
                            if outstanding_amt == 0:
                                outstanding_amt = principal_amt
                                
                            db_manager.add_loan(
                                user_id, loan_name, principal_amt, interest_rate, 
                                monthly_emi, outstanding_amt, years_left, start_date
                            )
                            st.success(f"Registered loan account '{loan_name}'!")
                            st.toast("Loan added successfully!", icon="🏠")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Error registering loan: {e}")
                    else:
                        st.error("Please enter a valid loan name and principal amount.")

        # Active Loans display
        with col2:
            st.subheader("Active Loan Accounts")
            loans = db_manager.get_loans(user_id)
            
            if not loans:
                st.info("No active loan or mortgage records found. Register your home loans on the left!")
            else:
                for idx, loan in enumerate(loans):
                    loan_id = loan['id']
                    name = loan['loan_name']
                    principal = float(loan['principal_amount'])
                    rate = float(loan['interest_rate'])
                    emi = float(loan['monthly_emi'])
                    outstanding = float(loan['outstanding_amount'])
                    yrs_left = float(loan['years_left'])
                    s_date = loan['start_date']
                    
                    # Compute payment metrics
                    amount_paid = max(0.00, principal - outstanding)
                    percent_paid = min(100.0, (amount_paid / principal * 100.0)) if principal > 0 else 0
                    
                    st.markdown(f"""
                    <div style='background-color: #171E2E; padding: 18px; border-radius: 10px; border: 1px solid rgba(255,255,255,0.05); margin-bottom: 15px;'>
                        <div style='display: flex; justify-content: space-between; align-items: center; border-bottom: 1px solid rgba(255,255,255,0.05); padding-bottom: 8px;'>
                            <strong style='font-size: 1.15rem; color: #F3F4F6;'>🏠 {name}</strong>
                            <span style='color: #10B981; font-weight: bold; font-size: 0.95rem;'>{percent_paid:.1f}% Paid Off</span>
                        </div>
                        <div style='display: grid; grid-template-columns: repeat(3, 1fr); gap: 15px; margin-top: 12px; font-size: 0.9rem;'>
                            <div>
                                <span style='color: #9CA3AF;'>Original Principal</span><br>
                                <strong style='color: #F3F4F6;'>₹{principal:,.2f}</strong>
                            </div>
                            <div>
                                <span style='color: #EF4444;'>Home Loan Left</span><br>
                                <strong style='color: #EF4444; font-size: 1.05rem;'>₹{outstanding:,.2f}</strong>
                            </div>
                            <div>
                                <span style='color: #9CA3AF;'>Interest Rate</span><br>
                                <strong style='color: #F3F4F6;'>{rate:.2f}% p.a.</strong>
                            </div>
                            <div>
                                <span style='color: #9CA3AF;'>Monthly EMI</span><br>
                                <strong style='color: #F3F4F6;'>₹{emi:,.2f}</strong>
                            </div>
                            <div>
                                <span style='color: #9CA3AF;'>Years Remaining</span><br>
                                <strong style='color: #F3F4F6;'>{yrs_left:.1f} Years</strong>
                            </div>
                            <div>
                                <span style='color: #9CA3AF;'>Paid till Date</span><br>
                                <strong style='color: #10B981;'>₹{amount_paid:,.2f}</strong>
                            </div>
                        </div>
                    </div>
                    """, unsafe_allow_html=True)
                    st.progress(percent_paid / 100.0)
                    
                    # EMI payment & delete actions
                    pay_col1, pay_col2, del_col = st.columns([1.5, 1.5, 1])
                    
                    with pay_col1:
                        # Quick record EMI payment
                        pay_date = st.date_input("EMI Date", value=date.today(), key=f"emi_date_{loan_id}")
                    with pay_col2:
                        st.markdown("<div style='height: 4px;'></div>", unsafe_allow_html=True)
                        if st.button(f"Pay EMI (₹{emi:,.0f})", key=f"pay_emi_btn_{loan_id}", type="primary", use_container_width=True):
                            try:
                                db_manager.record_emi_payment(user_id, loan_id, emi, pay_date)
                                st.success(f"Recorded EMI payment of ₹{emi:,.2f} for {name}!")
                                st.toast("EMI Paid & Logged!", icon="💵")
                                st.rerun()
                            except Exception as e:
                                st.error(str(e))
                    with del_col:
                        st.markdown("<div style='height: 4px;'></div>", unsafe_allow_html=True)
                        if st.button("Remove Loan", key=f"del_loan_{loan_id}", type="secondary", use_container_width=True):
                            db_manager.delete_loan(user_id, loan_id)
                            st.toast("Loan deleted!", icon="🗑️")
                            st.rerun()
                            
                    st.markdown("<br><hr>", unsafe_allow_html=True)

    # --- TAB 2: CREDIT CARD TRACKER ---
    with tab2:
        cc_col1, cc_col2 = st.columns([1, 2])
        
        # Add new credit card Form
        with cc_col1:
            st.subheader("Add Credit Card")
            with st.form("credit_card_form", clear_on_submit=True):
                card_name = st.text_input("Card Name", placeholder="e.g. HDFC Regalia CC")
                credit_limit = st.number_input("Credit Limit (₹)", min_value=1000.0, step=10000.0, format="%.2f")
                outstanding_balance = st.number_input("Outstanding Balance / Current Bill (₹)", min_value=0.0, step=1000.0, format="%.2f")
                due_date = st.date_input("Payment Due Date", value=date.today() + pd.Timedelta(days=15))
                
                submit_card_btn = st.form_submit_button("Record Card", type="primary")
                
                if submit_card_btn:
                    if len(card_name.strip()) > 0 and credit_limit > 0:
                        try:
                            db_manager.add_credit_card(user_id, card_name, credit_limit, outstanding_balance, due_date)
                            st.success(f"Credit Card '{card_name}' registered!")
                            st.toast("Credit Card registered!", icon="💳")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Error registering card: {e}")
                    else:
                        st.error("Please enter a valid card name and credit limit.")
                        
        # Active credit cards list
        with cc_col2:
            st.subheader("Active Credit Cards")
            cards = db_manager.get_credit_cards(user_id)
            
            if not cards:
                st.info("No registered Credit Cards found. Add cards on the left to track credit limit utilization.")
            else:
                today_dt = date.today()
                
                for idx, card in enumerate(cards):
                    card_id = card['id']
                    name = card['card_name']
                    limit = float(card['credit_limit'])
                    outstanding = float(card['outstanding_balance'])
                    d_date = card['due_date']
                    
                    if isinstance(d_date, str):
                        d_date = datetime.strptime(d_date, "%Y-%m-%d").date()
                        
                    days_remaining = (d_date - today_dt).days
                    available_credit = max(0.00, limit - outstanding)
                    utilization_ratio = (outstanding / limit * 100.0) if limit > 0 else 0
                    
                    # Highlight alert colors for high utilization
                    util_color = "#10B981"
                    if utilization_ratio > 50.0:
                        util_color = "#F59E0B"
                    if utilization_ratio > 80.0:
                        util_color = "#EF4444"
                        
                    # Highlight alert color for due date
                    due_tag = ""
                    border_color = "rgba(255,255,255,0.05)"
                    if outstanding > 0:
                        if days_remaining < 0:
                            border_color = "#EF4444"
                            due_tag = f"<span style='color: #EF4444; font-weight: bold;'>⚠️ OVERDUE BY {abs(days_remaining)} DAYS</span>"
                        elif days_remaining <= 3:
                            border_color = "#F59E0B"
                            due_tag = f"<span style='color: #F59E0B; font-weight: bold;'>⏳ DUE IN {days_remaining} DAYS</span>"
                        else:
                            due_tag = f"<span style='color: #9CA3AF;'>Due in {days_remaining} days</span>"
                    else:
                        due_tag = "<span style='color: #10B981;'>No Bill Outstanding</span>"

                    st.markdown(f"""
                    <div style='background-color: #171E2E; padding: 18px; border-radius: 10px; border: 1px solid {border_color}; margin-bottom: 15px;'>
                        <div style='display: flex; justify-content: space-between; align-items: center; border-bottom: 1px solid rgba(255,255,255,0.05); padding-bottom: 8px;'>
                            <strong style='font-size: 1.15rem; color: #F3F4F6;'>💳 {name}</strong>
                            {due_tag}
                        </div>
                        <div style='display: grid; grid-template-columns: repeat(3, 1fr); gap: 15px; margin-top: 12px; font-size: 0.9rem;'>
                            <div>
                                <span style='color: #9CA3AF;'>Credit Limit</span><br>
                                <strong style='color: #F3F4F6;'>₹{limit:,.2f}</strong>
                            </div>
                            <div>
                                <span style='color: #EF4444;'>Outstanding Balance</span><br>
                                <strong style='color: #EF4444; font-size: 1.05rem;'>₹{outstanding:,.2f}</strong>
                            </div>
                            <div>
                                <span style='color: #10B981;'>Available Credit</span><br>
                                <strong style='color: #10B981;'>₹{available_credit:,.2f}</strong>
                            </div>
                            <div>
                                <span style='color: #9CA3AF;'>Statement Due Date</span><br>
                                <strong style='color: #F3F4F6;'>{d_date}</strong>
                            </div>
                            <div>
                                <span style='color: #9CA3AF;'>Utilization Ratio</span><br>
                                <strong style='color: {util_color};'>{utilization_ratio:.1f}%</strong>
                            </div>
                        </div>
                    </div>
                    """, unsafe_allow_html=True)
                    st.progress(min(1.0, utilization_ratio / 100.0))
                    
                    # Actions layout
                    act_col1, act_col2, act_col3 = st.columns([1.5, 1.5, 1])
                    
                    # Action 1: Direct balance update (e.g. statement update)
                    with act_col1:
                        new_bal = st.number_input(
                            "New Balance (₹)",
                            min_value=0.0,
                            max_value=max(float(limit * 10.0), float(outstanding * 2.0)),
                            value=float(outstanding),
                            key=f"cc_bal_input_{card_id}",
                            step=500.0,
                            format="%.2f"
                        )
                        if new_bal != outstanding:
                            db_manager.update_card_outstanding(user_id, card_id, new_bal)
                            st.toast("Card outstanding balance updated!", icon="✏️")
                            st.rerun()
                            
                    # Action 2: Pay off CC bill
                    with act_col2:
                        pay_amt = st.number_input(
                            "Payment Amount (₹)",
                            min_value=0.0,
                            max_value=max(float(limit * 10.0), float(outstanding * 10.0), 1.0),
                            value=float(outstanding) if outstanding > 0 else 0.0,
                            key=f"cc_pay_input_{card_id}",
                            step=100.0,
                            format="%.2f"
                        )
                        pay_cc_date = st.date_input("Payment Date", value=date.today(), key=f"cc_pay_date_{card_id}")
                        if st.button("Pay CC Bill", key=f"cc_pay_btn_{card_id}", type="primary", use_container_width=True):
                            if pay_amt > 0:
                                try:
                                    db_manager.record_card_payment(user_id, card_id, pay_amt, pay_cc_date)
                                    st.success(f"Recorded credit card payment of ₹{pay_amt:,.2f} for {name}!")
                                    st.toast("Card paid & logged!", icon="💳")
                                    st.rerun()
                                except Exception as e:
                                    st.error(str(e))
                            else:
                                st.error("Please enter a valid payment amount.")
                    
                    # Action 3: Delete card
                    with act_col3:
                        st.markdown("<div style='height: 28px;'></div>", unsafe_allow_html=True)
                        if st.button("Remove Card", key=f"del_cc_{card_id}", type="secondary", use_container_width=True):
                            db_manager.delete_credit_card(user_id, card_id)
                            st.toast("Card deleted!", icon="🗑️")
                            st.rerun()
                            
                    st.markdown("<br><hr>", unsafe_allow_html=True)

    # --- TAB 3: INSURANCE POLICIES ---
    with tab3:
        ins_col1, ins_col2 = st.columns([1, 2])
        
        # Add new Insurance Policy Form
        with ins_col1:
            st.subheader("Add Insurance Policy")
            with st.form("insurance_form", clear_on_submit=True):
                policy_name = st.text_input("Policy Name", placeholder="e.g. LIC Tech Term Plan")
                insurance_type = st.selectbox("Insurance Type", ["Health", "Life", "Vehicle", "Home", "Travel", "Other"])
                policy_number = st.text_input("Policy Number / ID", placeholder="e.g. POL-123456")
                coverage_amt = st.number_input("Sum Assured / Coverage Amount (₹)", min_value=1000.0, step=10000.0, format="%.2f")
                premium_amt = st.number_input("Premium Amount (₹)", min_value=1.0, step=500.0, format="%.2f")
                premium_freq = st.selectbox("Premium Frequency", ["Monthly", "Quarterly", "Half-Yearly", "Annually"])
                next_due = st.date_input("Next Premium Due Date", value=date.today() + pd.Timedelta(days=30))
                
                submit_policy_btn = st.form_submit_button("Record Policy", type="primary")
                
                if submit_policy_btn:
                    if len(policy_name.strip()) > 0 and coverage_amt > 0 and premium_amt > 0:
                        try:
                            db_manager.add_insurance(
                                user_id, policy_name, insurance_type, policy_number,
                                coverage_amt, premium_amt, premium_freq, next_due
                            )
                            st.success(f"Registered policy '{policy_name}'!")
                            st.toast("Policy added successfully!", icon="🛡️")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Error registering policy: {e}")
                    else:
                        st.error("Please enter a valid policy name, coverage, and premium amount.")

        # Active Insurance Policies display
        with ins_col2:
            st.subheader("Active Insurance Policies")
            policies = db_manager.get_insurances(user_id)
            
            if not policies:
                st.info("No active insurance records found. Register your insurance policies on the left!")
            else:
                today_dt = date.today()
                for idx, policy in enumerate(policies):
                    policy_id = policy['id']
                    name = policy['policy_name']
                    ins_type = policy['insurance_type']
                    pol_num = policy['policy_number']
                    coverage = float(policy['coverage_amount'])
                    premium = float(policy['premium_amount'])
                    frequency = policy['premium_frequency']
                    due_date_val = policy['next_due_date']
                    
                    if isinstance(due_date_val, str):
                        due_date_val = datetime.strptime(due_date_val, "%Y-%m-%d").date()
                        
                    days_remaining = (due_date_val - today_dt).days
                    
                    # Compute due dates warnings and tag details
                    due_tag = ""
                    border_color = "rgba(255,255,255,0.05)"
                    if days_remaining < 0:
                        border_color = "#EF4444"
                        due_tag = f"<span style='color: #EF4444; font-weight: bold;'>⚠️ OVERDUE BY {abs(days_remaining)} DAYS</span>"
                    elif days_remaining <= 5:
                        border_color = "#F59E0B"
                        due_tag = f"<span style='color: #F59E0B; font-weight: bold;'>⏳ DUE IN {days_remaining} DAYS</span>"
                    else:
                        due_tag = f"<span style='color: #9CA3AF;'>Due in {days_remaining} days</span>"
                        
                    st.markdown(f"""
                    <div style='background-color: #171E2E; padding: 18px; border-radius: 10px; border: 1px solid {border_color}; margin-bottom: 15px;'>
                        <div style='display: flex; justify-content: space-between; align-items: center; border-bottom: 1px solid rgba(255,255,255,0.05); padding-bottom: 8px;'>
                            <strong style='font-size: 1.15rem; color: #F3F4F6;'>🛡️ {name} ({ins_type})</strong>
                            {due_tag}
                        </div>
                        <div style='display: grid; grid-template-columns: repeat(3, 1fr); gap: 15px; margin-top: 12px; font-size: 0.9rem;'>
                            <div>
                                <span style='color: #9CA3AF;'>Policy Number</span><br>
                                <strong style='color: #F3F4F6;'>{pol_num if pol_num else "N/A"}</strong>
                            </div>
                            <div>
                                <span style='color: #10B981;'>Coverage (Sum Assured)</span><br>
                                <strong style='color: #10B981; font-size: 1.05rem;'>₹{coverage:,.2f}</strong>
                            </div>
                            <div>
                                <span style='color: #9CA3AF;'>Premium ({frequency})</span><br>
                                <strong style='color: #F3F4F6;'>₹{premium:,.2f}</strong>
                            </div>
                            <div>
                                <span style='color: #9CA3AF;'>Next Due Date</span><br>
                                <strong style='color: #F3F4F6;'>{due_date_val}</strong>
                            </div>
                        </div>
                    </div>
                    """, unsafe_allow_html=True)
                    
                    # Quick record Premium payment & delete actions
                    pay_col1, pay_col2, del_col = st.columns([1.5, 1.5, 1])
                    
                    with pay_col1:
                        premium_pay_date = st.date_input("Payment Date", value=date.today(), key=f"ins_date_{policy_id}")
                    with pay_col2:
                        st.markdown("<div style='height: 4px;'></div>", unsafe_allow_html=True)
                        if st.button(f"Pay Premium (₹{premium:,.0f})", key=f"pay_ins_btn_{policy_id}", type="primary", use_container_width=True):
                            try:
                                new_due = db_manager.record_insurance_premium_payment(user_id, policy_id, premium_pay_date)
                                st.success(f"Recorded premium payment! Next due date: {new_due}")
                                st.toast("Premium Paid & Logged!", icon="💵")
                                st.rerun()
                            except Exception as e:
                                st.error(str(e))
                    with del_col:
                        st.markdown("<div style='height: 4px;'></div>", unsafe_allow_html=True)
                        if st.button("Remove Policy", key=f"del_ins_{policy_id}", type="secondary", use_container_width=True):
                            db_manager.delete_insurance(user_id, policy_id)
                            st.toast("Policy deleted!", icon="🗑️")
                            st.rerun()
                            
                    st.markdown("<br><hr>", unsafe_allow_html=True)
