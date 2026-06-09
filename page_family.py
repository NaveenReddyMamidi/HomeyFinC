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

def render_family():
    st.title("👨‍👩‍👧 Family Workspace & Shared Budgets")
    st.markdown("---")

    user_id = st.session_state['user_id']
    username = st.session_state['username']

    tab_links, tab_consolidated, tab_splits = st.tabs([
        "🔗 Family Link Invites", 
        "🏛️ Household Consolidated Wealth", 
        "🤝 Expense Splits & Settlements"
    ])

    # ==================== TAB 1: INVITES & LINKS ====================
    with tab_links:
        col_inv1, col_inv2 = st.columns([1, 1.5])
        
        with col_inv1:
            st.subheader("Link with Family Member")
            st.markdown("Enter the username of a registered family member to link workspaces.")
            with st.form("invite_form", clear_on_submit=True):
                target_user = st.text_input("Username to invite", placeholder="e.g. demo")
                submit_inv = st.form_submit_button("Send Link Invitation", type="primary", use_container_width=True)
                if submit_inv:
                    if target_user.strip().lower() == username.lower():
                        st.error("You cannot link workspaces with yourself!")
                    elif len(target_user.strip()) > 0:
                        try:
                            db_manager.send_family_request(user_id, target_user)
                            st.success(f"Link invitation sent to '{target_user}'!")
                            st.toast("Link request sent!", icon="🔗")
                        except Exception as e:
                            st.error(f"Failed to invite: {e}")
                    else:
                        st.error("Please enter a valid username.")

        with col_inv2:
            st.subheader("Link Requests Ledger")
            
            # 1. Pending Incoming Requests
            requests = db_manager.get_family_requests(user_id)
            if requests:
                st.markdown("**Pending Incoming Invitations:**")
                for req in requests:
                    req_col1, req_col2 = st.columns([2, 1])
                    req_col1.markdown(f"👤 **{req['requester_name'].capitalize()}** invites you to share workspaces.")
                    if req_col2.button("Accept Request", key=f"acc_req_{req['user_id']}", type="primary"):
                        try:
                            db_manager.accept_family_request(user_id, req['user_id'])
                            st.success(f"Linked with {req['requester_name'].capitalize()}!")
                            st.toast("Workspaces linked!", icon="✅")
                            st.rerun()
                        except Exception as e:
                            st.error(str(e))
                st.markdown("---")

            # 2. Fully Linked Members
            links = db_manager.get_linked_family_members(user_id)
            if not links:
                st.info("No workspaces currently linked. Send an invite on the left or accept pending link requests!")
            else:
                st.markdown("**Linked Family Members:**")
                for link in links:
                    link_col1, link_col2 = st.columns([2, 1])
                    link_col1.markdown(f"👤 **{link['member_name'].capitalize()}** (Status: *Connected*)")
                    if link_col2.button("Disconnect Link", key=f"del_link_{link['member_id']}", type="secondary"):
                        try:
                            db_manager.delete_family_link(user_id, link['member_id'])
                            st.success(f"Disconnected from {link['member_name'].capitalize()}")
                            st.toast("Workspaces unlinked!", icon="🗑️")
                            st.rerun()
                        except Exception as e:
                            st.error(str(e))

    # ==================== TAB 2: CONSOLIDATED HOUSEHOLD ====================
    with tab_consolidated:
        links = db_manager.get_linked_family_members(user_id)
        if not links:
            st.info("🏛️ Link your account with a family member in the first tab to see a consolidated household balance sheet!")
        else:
            st.subheader("🏛️ Consolidated Household Dashboard")
            st.markdown("Combines data across all linked family member profiles in real-time.")

            # Construct consolidated figures
            user_list = [user_id] + [l['member_id'] for l in links]
            user_names = {user_id: username.capitalize()}
            for l in links:
                user_names[l['member_id']] = l['member_name'].capitalize()

            house_data = []
            
            for uid in user_list:
                # Fetch details for each user
                try:
                    sav = db_manager.get_savings(uid)
                    exp = db_manager.get_expenses(uid)
                    loans = db_manager.get_loans(uid)
                    cards = db_manager.get_credit_cards(uid)
                    fds = db_manager.get_fixed_deposits(uid)
                    ppf = db_manager.get_ppf_accounts(uid)
                    ssy = db_manager.get_ssy_accounts(uid)
                except:
                    continue

                exclude_cats = ('Public Provident Fund (PPF)', 'Sukanya Samriddhi Yojana (SSY)', 'Fixed/Recurring Deposit', 'Provident Fund (PF)')
                gen_savings = sum(float(s['amount']) for s in sav if s['category'] not in exclude_cats)
                pf_sum = sum(float(s['amount']) for s in sav if s['category'] == 'Provident Fund (PF)')
                ppf_sum = sum(float(a['current_balance']) for a in ppf)
                ssy_sum = sum(float(a['current_balance']) for a in ssy)
                fds_sum = sum(float(fd['current_balance']) for fd in fds)
                
                total_fin_assets = gen_savings + pf_sum + ppf_sum + ssy_sum + fds_sum
                total_debt = sum(float(l['outstanding_amount']) for l in loans) + sum(float(c['outstanding_balance']) for c in cards)
                net_worth = total_fin_assets - total_debt

                # Spend this month
                today = date.today()
                month_start = date(today.year, today.month, 1)
                spend_m = sum(float(e['amount']) for e in exp if e['expense_date'] >= month_start)

                house_data.append({
                    "User": user_names[uid],
                    "Financial Assets": total_fin_assets,
                    "Total Liabilities": total_debt,
                    "Net Worth": net_worth,
                    "Monthly Spending": spend_m
                })

            df_house = pd.DataFrame(house_data)

            # Consolidated KPIs
            tot_assets = df_house["Financial Assets"].sum()
            tot_liabs = df_house["Total Liabilities"].sum()
            tot_net = df_house["Net Worth"].sum()
            tot_spend = df_house["Monthly Spending"].sum()

            h_col1, h_col2, h_col3, h_col4 = st.columns(4)
            h_col1.metric("Household Net Worth", f"₹{tot_net:,.2f}")
            h_col2.metric("Household Assets", f"₹{tot_assets:,.2f}")
            h_col3.metric("Household Liabilities", f"₹{tot_liabs:,.2f}")
            h_col4.metric("Consolidated Spend (This Month)", f"₹{tot_spend:,.2f}")

            # Charts comparing users
            st.markdown("<br>", unsafe_allow_html=True)
            chart_col1, chart_col2 = st.columns(2)
            
            with chart_col1:
                # Net worth comparison
                fig_nw = go.Figure()
                fig_nw.add_trace(go.Bar(
                    x=df_house["User"],
                    y=df_house["Net Worth"],
                    marker_color='#6366F1'
                ))
                fig_nw.update_layout(
                    title="Net Worth Share per Member",
                    height=280,
                    margin=dict(l=10, r=10, t=40, b=10)
                )
                st.plotly_chart(style_plotly_chart(fig_nw), use_container_width=True)

            with chart_col2:
                # Monthly spending comparison
                fig_spend = go.Figure()
                fig_spend.add_trace(go.Bar(
                    x=df_house["User"],
                    y=df_house["Monthly Spending"],
                    marker_color='#EF4444'
                ))
                fig_spend.update_layout(
                    title="Monthly Expenses comparison",
                    height=280,
                    margin=dict(l=10, r=10, t=40, b=10)
                )
                st.plotly_chart(style_plotly_chart(fig_spend), use_container_width=True)

    # ==================== TAB 3: SPLITS & SETTLEMENTS ====================
    with tab_splits:
        links = db_manager.get_linked_family_members(user_id)
        if not links:
            st.info("🤝 Link your account with a family member in the first tab to log splits and settle balances!")
        else:
            col_sp1, col_sp2 = st.columns([1, 1.5])
            
            with col_sp1:
                st.subheader("Record Split Bill")
                
                # Split form
                with st.form("split_bill_form", clear_on_submit=True):
                    split_member = st.selectbox(
                        "Split with Member",
                        options=[(l['member_id'], l['member_name'].capitalize()) for l in links],
                        format_func=lambda x: x[1]
                    )
                    
                    bill_desc = st.text_input("Bill Description", placeholder="e.g. Electricity Bill or Dinner out")
                    bill_total = st.number_input("Total Bill Amount (₹)", min_value=1.0, step=10.0, format="%.2f")
                    
                    split_ratio = st.radio("Split Ratio", ["50 / 50 Split", "I paid, they owe me all", "They paid, I owe them all"])
                    
                    submit_split = st.form_submit_button("Record Split Bill", type="primary", use_container_width=True)
                    
                    if submit_split and bill_total > 0 and bill_desc:
                        try:
                            # 1. Log actual expense first into current user's expenses
                            exp_id = db_manager.add_expense(
                                user_id, 
                                date.today(), 
                                bill_total, 
                                "Miscellaneous", 
                                f"Split Payout: {bill_desc}"
                            )
                            
                            # 2. Determine split amount
                            debtor_id = split_member[0]
                            payer_id = user_id
                            
                            if split_ratio == "50 / 50 Split":
                                split_amt = bill_total / 2.0
                            elif split_ratio == "I paid, they owe me all":
                                split_amt = bill_total
                            else: # They paid, I owe them all
                                split_amt = bill_total
                                payer_id = split_member[0]
                                debtor_id = user_id
                                
                            db_manager.add_expense_split(exp_id, payer_id, debtor_id, split_amt)
                            st.success("Split registered successfully!")
                            st.toast("Bill split recorded!", icon="🤝")
                            st.rerun()
                        except Exception as e:
                            st.error(str(e))

            with col_sp2:
                st.subheader("Settlements Ledger")
                
                splits = db_manager.get_user_expense_splits(user_id)
                
                if not splits:
                    st.info("No active bill splits or payments pending.")
                else:
                    # Calculate net balances
                    net_balance = 0.0
                    
                    unpaid_splits = [s for s in splits if s['status'] == 'Unpaid']
                    
                    if not unpaid_splits:
                        st.success("🎉 **All bills settled!** No outstanding splits.")
                    else:
                        for s in unpaid_splits:
                            s_id = s['id']
                            desc = s['description']
                            amt = float(s['amount'])
                            p_name = s['payer_name']
                            d_name = s['debtor_name']
                            
                            if s['payer_id'] == user_id:
                                # They owe me
                                text = f"🟢 **{d_name.capitalize()}** owes you **₹{amt:,.2f}** for *'{desc}'*"
                                pay_label = "Settle (Mark Paid)"
                            else:
                                # I owe them
                                text = f"🔴 You owe **{p_name.capitalize()}** **₹{amt:,.2f}** for *'{desc}'*"
                                pay_label = "Pay & Settle"
                                
                            st.markdown(f"""
                            <div style='background-color: #171E2E; padding: 12px; border-radius: 8px; border: 1px solid rgba(255,255,255,0.05); margin-bottom: 8px; display: flex; justify-content: space-between; align-items: center;'>
                                <div>{text}</div>
                            </div>
                            """, unsafe_allow_html=True)
                            
                            if st.button(pay_label, key=f"settle_btn_{s_id}"):
                                try:
                                    db_manager.update_split_status(s_id, 'Paid')
                                    st.success("Split marked as settled!")
                                    st.toast("Bill split settled!", icon="✅")
                                    st.rerun()
                                except Exception as e:
                                    st.error(str(e))
                                    
                    # History of settled splits
                    paid_splits = [s for s in splits if s['status'] == 'Paid']
                    if paid_splits:
                        st.markdown("---")
                        with st.expander("👁️ View Settled Splits History"):
                            df_paid = pd.DataFrame(paid_splits)
                            df_paid_display = df_paid[['expense_date', 'description', 'amount', 'payer_name', 'debtor_name']].copy()
                            df_paid_display.columns = ['Date', 'Description', 'Amount (₹)', 'Paid By', 'Owed By']
                            st.dataframe(df_paid_display, use_container_width=True, hide_index=True)
