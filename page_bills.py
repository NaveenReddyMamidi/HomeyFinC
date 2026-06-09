import streamlit as st
import pandas as pd
from datetime import datetime, date
import db_manager
import notifications
import os

def render_bills():
    st.title("📅 Bills & Notifications Center")
    st.markdown("---")

    user_id = st.session_state['user_id']

    tab1, tab2 = st.tabs(["📝 Bills Planner", "⚙️ Notification & Integration Settings"])

    # Predefined bill categories (matches expense categories)
    BILL_CATEGORIES = ["Rent/Utilities", "Food", "Shopping", "Entertainment", "Travel", "Healthcare", "Miscellaneous"]

    # --- TAB 1: BILLS PLANNER ---
    with tab1:
        col1, col2 = st.columns([1, 2])
        
        with col1:
            st.subheader("Add Upcoming Bill")
            bill_name = st.text_input("Bill Name", placeholder="e.g. Netflix subscription")
            amount = st.number_input("Amount (₹)", min_value=0.01, step=10.0, format="%.2f")
            due_date = st.date_input("Due Date", value=date.today() + pd.Timedelta(days=7))
            
            # Load user bill categories dynamically from history
            db_cats = db_manager.get_user_bill_categories(user_id)
            default_cats = ["Rent/Utilities", "Food", "Shopping", "Entertainment", "Travel", "Healthcare", "Miscellaneous", "Home Loan/EMI", "Credit Card Bill", "Insurance"]
            all_cats = sorted(list(set(default_cats + db_cats)))
            
            category_selection = st.selectbox("Category", all_cats + ["+ Add Custom Category..."])
            
            category = category_selection
            if category_selection == "+ Add Custom Category...":
                custom_category_input = st.text_input("Enter Custom Category Name", placeholder="e.g. Subscriptions")
                category = custom_category_input.strip()
                
            submit_btn = st.button("Schedule Bill", type="primary", use_container_width=True)
            
            if submit_btn:
                if not category:
                    st.error("Please specify a category.")
                elif len(bill_name.strip()) > 0 and amount > 0:
                    try:
                        db_manager.add_bill(user_id, bill_name, amount, due_date, category)
                        st.success(f"Scheduled bill '{bill_name}' successfully!")
                        st.toast("Bill scheduled!", icon="📅")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Error scheduling bill: {e}")
                else:
                    st.error("Please enter a valid bill name and amount.")

        with col2:
            st.subheader("Pending Bills Queue")
            
            pending_bills = db_manager.get_bills(user_id, status="Pending")
            today_dt = date.today()
            
            if not pending_bills:
                st.success("🎉 **No pending bills!** All bills are paid up.")
            else:
                for idx, bill in enumerate(pending_bills):
                    bill_id = bill['id']
                    name = bill['bill_name']
                    amount = float(bill['amount'])
                    d_date = bill['due_date']
                    
                    if isinstance(d_date, str):
                        d_date = datetime.strptime(d_date, "%Y-%m-%d").date()
                        
                    days_remaining = (d_date - today_dt).days
                    
                    # Determine styling based on urgency
                    border_color = "rgba(255,255,255,0.05)"
                    tag = ""
                    
                    if days_remaining < 0:
                        border_color = "#EF4444"
                        tag = f"<span style='color: #EF4444; font-weight: bold;'>⚠️ OVERDUE BY {abs(days_remaining)} DAYS</span>"
                    elif days_remaining <= 3:
                        border_color = "#F59E0B"
                        tag = f"<span style='color: #F59E0B; font-weight: bold;'>⏳ DUE IN {days_remaining} DAYS</span>"
                    else:
                        tag = f"<span style='color: #9CA3AF;'>Due in {days_remaining} days</span>"

                    # Channel states
                    email_state = "✅ Sent" if bill['email_sent'] else "❌ Pending"
                    sms_state = "✅ Sent" if bill['sms_sent'] else "❌ Pending"

                    st.markdown(f"""
                    <div style='background-color: #171E2E; padding: 15px; border-radius: 8px; border: 1px solid {border_color}; margin-bottom: 12px;'>
                        <div style='display: flex; justify-content: space-between; align-items: center;'>
                            <strong style='font-size: 1.1rem; color: #F3F4F6;'>📄 {name}</strong>
                            <strong style='font-size: 1.1rem; color: #EF4444;'>₹{amount:,.2f}</strong>
                        </div>
                        <div style='display: flex; justify-content: space-between; margin-top: 5px; font-size: 0.9rem;'>
                            <span style='color: #9CA3AF;'>Due: <strong>{d_date}</strong></span>
                            {tag}
                        </div>
                        <div style='display: flex; gap: 20px; margin-top: 10px; font-size: 0.8rem; color: #9CA3AF; border-top: 1px solid rgba(255,255,255,0.03); padding-top: 8px;'>
                            <span>📧 Email Dispatch: {email_state}</span>
                            <span>📱 SMS Dispatch: {sms_state}</span>
                        </div>
                    </div>
                    """, unsafe_allow_html=True)

                    # Mark paid & delete buttons
                    btn_col1, btn_col2 = st.columns(2)
                    with btn_col1:
                        if st.button("Mark as Paid", key=f"paid_bill_{bill_id}", type="primary"):
                            # Mark paid and add it to expenses!
                            db_manager.update_bill_status(user_id, bill_id, 'Paid')
                            # Also add to expenses table automatically to keep budget synced!
                            db_manager.add_expense(user_id, today_dt, amount, bill['category'], f"Bill Payment: {name}")
                            st.success(f"Marked '{name}' as Paid and recorded under expenses!")
                            st.toast("Bill paid & logged!", icon="✅")
                            st.rerun()
                    with btn_col2:
                        if st.button("Delete Bill", key=f"del_bill_{bill_id}", type="secondary"):
                            db_manager.delete_bill(user_id, bill_id)
                            st.toast("Bill removed!", icon="🗑️")
                            st.rerun()
                            
                    st.markdown("<br>", unsafe_allow_html=True)

            # Paid Bills History List
            st.markdown("---")
            st.subheader("Paid Bills History")
            paid_bills = db_manager.get_bills(user_id, status="Paid")
            
            if paid_bills:
                df_paid = pd.DataFrame(paid_bills)
                df_paid['due_date'] = pd.to_datetime(df_paid['due_date']).dt.date
                df_paid_formatted = df_paid[['bill_name', 'amount', 'due_date', 'category']].copy()
                df_paid_formatted.columns = ['Bill Name', 'Amount (₹)', 'Paid/Due Date', 'Category']
                st.dataframe(df_paid_formatted, use_container_width=True, hide_index=True)
            else:
                st.caption("No paid bills logged yet.")

    # --- TAB 2: SETTINGS & INTEGRATIONS ---
    with tab2:
        st.subheader("Notification Dispatch Controls")
        st.markdown("""
        Configure your Gmail SMTP credentials and Twilio settings. 
        These values are securely stored in your personal profile.
        """)

        # Fetch current user configs from PostgreSQL
        settings = db_manager.get_user_settings(user_id) or {}
        current_email = settings.get("smtp_email") or ""
        current_pass = settings.get("smtp_password") or ""
        current_rec_email = settings.get("receiver_email") or ""
        
        current_sid = settings.get("twilio_account_sid") or ""
        current_token = settings.get("twilio_auth_token") or ""
        current_phone = settings.get("twilio_phone_number") or ""
        current_rec_mobile = settings.get("receiver_mobile") or ""
        current_days_alert = settings.get("days_alert") or 3

        # Form for settings
        with st.form("settings_form"):
            col_mail, col_sms = st.columns(2)
            
            with col_mail:
                st.markdown("#### 📧 Gmail SMTP Configuration")
                smtp_email_in = st.text_input("Sender Gmail Address", value=current_email, placeholder="e.g. sender@gmail.com")
                smtp_pass_in = st.text_input("Sender App Password", value="********" if current_pass else "", type="password", placeholder="Enter Gmail App Password")
                receiver_email_in = st.text_input("Receiver Email Address", value=current_rec_email, placeholder="e.g. receiver@gmail.com")
                
                st.markdown("""
                > **Setting up Gmail App Passwords:**
                > 1. Go to your Google Account settings -> Security.
                > 2. Enable **2-Step Verification**.
                > 3. Search for **App Passwords**.
                > 4. Create an app password for 'Mail' / 'Other' and copy the 16-character code.
                """)
                
            with col_sms:
                st.markdown("#### 📱 Twilio SMS Configuration")
                twilio_sid_in = st.text_input("Twilio Account SID", value=current_sid, placeholder="Enter SID")
                twilio_token_in = st.text_input(
                    "Twilio Auth Token", 
                    value="********" if current_token else "", 
                    type="password", 
                    placeholder="Enter Auth Token"
                )
                twilio_phone_in = st.text_input("Twilio Phone Number", value=current_phone, placeholder="e.g. +1877xxxxxxx")
                receiver_mobile_in = st.text_input("Receiver Mobile Number", value=current_rec_mobile, placeholder="e.g. +1234567890")
                
                st.markdown("""
                > **Setting up Twilio SMS:**
                > 1. Create a free trial account at [twilio.com](https://www.twilio.com).
                > 2. Copy the Account SID and Auth Token from the console dashboard.
                > 3. Provision a free Twilio Phone Number and paste it above.
                """)
                
            days_alert = st.slider("Alert Trigger Window (Days before due date)", min_value=1, max_value=7, value=int(current_days_alert))
            
            save_settings = st.form_submit_button("Save Integration Credentials", type="primary")
            
            if save_settings:
                updates = {
                    "smtp_email": smtp_email_in,
                    "receiver_email": receiver_email_in,
                    "twilio_account_sid": twilio_sid_in,
                    "twilio_phone_number": twilio_phone_in,
                    "receiver_mobile": receiver_mobile_in,
                    "days_alert": days_alert
                }
                
                # Update password fields only if they are not masked (meaning they were changed)
                if smtp_pass_in != "********" and smtp_pass_in != "":
                    updates["smtp_password"] = smtp_pass_in
                elif smtp_pass_in == "":
                    updates["smtp_password"] = ""
                else:
                    updates["smtp_password"] = current_pass

                if twilio_token_in != "********" and twilio_token_in != "":
                    updates["twilio_auth_token"] = twilio_token_in
                elif twilio_token_in == "":
                    updates["twilio_auth_token"] = ""
                else:
                    updates["twilio_auth_token"] = current_token
                    
                try:
                    db_manager.save_user_settings(user_id, updates)
                    st.success("Credentials saved to your profile settings in PostgreSQL!")
                    st.toast("Credentials saved!", icon="⚙️")
                    st.rerun()
                except Exception as e:
                    st.error(f"Error saving settings: {e}")

        # Trigger manual check
        st.markdown("<br>", unsafe_allow_html=True)
        st.subheader("Manual Notification Dispatcher")
        
        trig_col1, trig_col2 = st.columns([2, 1])
        with trig_col1:
            st.markdown(f"""
            Clicking **Run Notifications Audit** scans database queues for all users' 
            pending bills due within **{days_alert} days** (or overdue) and attempts 
            to dispatch emails/SMS alerts.
            """)
        with trig_col2:
            st.markdown("<div style='height: 5px;'></div>", unsafe_allow_html=True)
            run_audit = st.button("🚀 Run Notifications Audit", type="secondary")
            if run_audit:
                with st.spinner("Analyzing bill records & attempting dispatch..."):
                    dispatched_count = notifications.check_and_send_due_bills(days_alert)
                st.success(f"Audit completed! Attempted delivery for **{dispatched_count}** overdue or upcoming notifications.")
                st.rerun()

        # Notification Audit Log Table
        st.markdown("---")
        st.subheader("Notification Log History")
        st.markdown("Displays the outcome of recent alert delivery attempts for your bills.")
        
        logs = db_manager.get_notification_logs(user_id, limit=25)
        
        if not logs:
            st.info("No notification delivery attempts logged in database yet.")
        else:
            df_logs = pd.DataFrame(logs)
            df_logs['sent_at'] = pd.to_datetime(df_logs['sent_at']).dt.strftime("%Y-%m-%d %H:%M:%S")
            df_logs['amount'] = df_logs['amount'].astype(float)
            
            df_logs_formatted = df_logs[['sent_at', 'bill_name', 'amount', 'notification_type', 'status', 'error_message']].copy()
            df_logs_formatted.columns = ['Timestamp', 'Bill Name', 'Amount (₹)', 'Channel', 'Outcome', 'Details / Error']
            
            st.dataframe(
                df_logs_formatted,
                use_container_width=True,
                hide_index=True,
                column_config={"Amount (₹)": st.column_config.NumberColumn(format="₹%.2f")}
            )
