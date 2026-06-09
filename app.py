import streamlit as st
import threading
import time
import os
from dotenv import load_dotenv

# Set page config FIRST before any other streamlit elements are rendered
st.set_page_config(
    page_title="HomeyFinC - Home Finance Hub",
    page_icon="💰",
    layout="wide",
    initial_sidebar_state="expanded"
)

import db_manager
import notifications
import page_dashboard
import page_expenses
import page_savings
import page_bills
import page_liabilities
import page_investments
import page_tax
import page_budget
import page_suggestions
import page_income
import page_debt_planner
import page_fire
import page_ocr
import page_ai_advisor
import page_family
import page_statement_parser
import page_robo_advisor

# 1. Initialize PostgreSQL database on app launch
try:
    db_manager.init_db()
except Exception as e:
    st.error(f"⚠️ Connection to PostgreSQL database failed. Check that your DB credentials in the `.env` file are correct and that the database service is running.")
    st.warning("You can update your database settings in the `.env` file in your workspace directory.")

# 2. Run background scheduler thread for due bills notification check (scans across users)
def background_checker():
    """Checks for upcoming and overdue bills once every hour in a background thread."""
    while True:
        try:
            notifications.check_and_send_due_bills()
        except Exception as e:
            print(f"Background check error: {e}")
        time.sleep(3600)  # Check every hour

if 'background_checker_active' not in st.session_state:
    st.session_state['background_checker_active'] = True
    bg_thread = threading.Thread(target=background_checker, daemon=True)
    bg_thread.start()

# 3. Premium Glassmorphic UI Custom CSS injection
st.markdown("""
<style>
    /* Google Fonts import */
    @import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;600;700&display=swap');

    /* Global fonts */
    html, body, [class*="css"], .stMarkdown, p, div, label {
        font-family: 'Outfit', sans-serif !important;
    }

    /* Style Streamlit Metric containers to look like floating glassmorphic cards */
    div[data-testid="metric-container"] {
        background: rgba(23, 30, 46, 0.85);
        border: 1px solid rgba(255, 255, 255, 0.05) !important;
        border-radius: 12px !important;
        padding: 18px 24px !important;
        box-shadow: 0 4px 15px rgba(0, 0, 0, 0.15) !important;
        backdrop-filter: blur(10px);
        -webkit-backdrop-filter: blur(10px);
        transition: transform 0.2s ease, box-shadow 0.2s ease;
    }
    
    div[data-testid="metric-container"]:hover {
        transform: translateY(-2px);
        box-shadow: 0 6px 20px rgba(99, 102, 241, 0.15) !important;
        border-color: rgba(99, 102, 241, 0.2) !important;
    }

    /* Adjust metrics text formatting */
    div[data-testid="stMetricValue"] {
        font-size: 1.85rem !important;
        font-weight: 700 !important;
        color: #F3F4F6 !important;
        letter-spacing: -0.025em;
    }

    div[data-testid="stMetricLabel"] {
        font-size: 0.9rem !important;
        color: #9CA3AF !important;
        font-weight: 600 !important;
        text-transform: uppercase;
        letter-spacing: 0.05em;
    }

    /* Custom buttons animation */
    button {
        transition: all 0.2s ease-in-out !important;
    }
    
    button:hover {
        transform: scale(1.02);
    }

    /* App content container margins */
    .block-container {
        padding-top: 2rem !important;
        padding-bottom: 2rem !important;
    }
    
    /* Sleek divider spacing */
    hr {
        margin: 1.5rem 0 !important;
        border-color: rgba(255, 255, 255, 0.08) !important;
    }
</style>
""", unsafe_allow_html=True)

# 4. Session State authentication gate
if 'user_id' not in st.session_state:
    # Render Sleek Centered Auth Gate
    st.markdown("""
    <div style='text-align: center; margin-bottom: 30px; margin-top: 50px;'>
        <h1 style='color: #6366F1; font-weight: 800; font-size: 2.8rem;'>💰 HomeyFinC</h1>
        <p style='color: #9CA3AF; font-size: 1.1rem;'>Premium Home Finance & Predictive Analytics Hub</p>
    </div>
    """, unsafe_allow_html=True)

    auth_col1, auth_col2, auth_col3 = st.columns([1, 1.5, 1])
    
    with auth_col2:
        auth_tab1, auth_tab2 = st.tabs(["🔑 Log In", "📝 Register Account"])
        
        # Log In form
        with auth_tab1:
            with st.form("login_form"):
                l_username = st.text_input("Username", placeholder="e.g. naveen")
                l_password = st.text_input("Password", type="password", placeholder="Enter your password")
                login_submit = st.form_submit_button("Sign In to Workspace", type="primary", use_container_width=True)
                
                if login_submit:
                    if l_username.strip() and l_password.strip():
                        user = db_manager.login_user(l_username, l_password)
                        if user:
                            st.session_state['user_id'] = user['id']
                            st.session_state['username'] = user['username']
                            st.toast(f"Welcome back, {user['username']}!", icon="🔑")
                            st.rerun()
                        else:
                            st.error("Invalid username or password credentials.")
                    else:
                        st.error("Please fill in both username and password fields.")
                        
        # Register form
        with auth_tab2:
            with st.form("register_form"):
                r_username = st.text_input("Choose Username", placeholder="e.g. guest")
                r_password = st.text_input("Password", type="password", placeholder="Choose secure password")
                r_confirm = st.text_input("Confirm Password", type="password", placeholder="Re-enter password")
                register_submit = st.form_submit_button("Create Account", type="primary", use_container_width=True)
                
                if register_submit:
                    u_clean = r_username.strip().lower()
                    if not u_clean or not r_password.strip():
                        st.error("Please fill in all registration fields.")
                    elif len(r_password) < 6:
                        st.error("Password must be at least 6 characters long.")
                    elif r_password != r_confirm:
                        st.error("Passwords do not match.")
                    elif db_manager.check_username_exists(u_clean):
                        st.error(f"Username '{u_clean}' is already registered. Try another!")
                    else:
                        try:
                            new_id = db_manager.register_user(u_clean, r_password)
                            st.session_state['user_id'] = new_id
                            st.session_state['username'] = u_clean
                            st.success(f"Account registered successfully!")
                            st.toast("Welcome to HomeyFinC!", icon="🚀")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Registration failed: {e}")
else:
    # User is logged in, render the main workspace dashboard
    user_id = st.session_state['user_id']
    username = st.session_state['username']
    
    # 5. Sidebar Navigation layout
    with st.sidebar:
        st.markdown(f"""
        <div style='text-align: center; padding-top: 10px;'>
            <h1 style='color: #6366F1; font-weight: 800; font-size: 2.2rem; margin-bottom: 0px;'>HomeyFinC 💰</h1>
            <p style='color: #9CA3AF; font-size: 0.95rem; margin-top: 0px;'>Premium Home Finance Hub</p>
            <div style='background: rgba(99, 102, 241, 0.1); border-radius: 6px; padding: 4px 10px; display: inline-block; margin-top: 5px;'>
                <span style='color: #F3F4F6; font-size: 0.85rem; font-weight: bold;'>👤 User: {username.capitalize()}</span>
            </div>
        </div>
        """, unsafe_allow_html=True)
        
        st.markdown("---")
        
        menu_selection = st.radio(
            "NAVIGATION MENU",
            ["Dashboard", "Expenses Tracker", "Budget & Net Worth", "Savings Tracker", "Investments & Deposits", "Liabilities & Insurances", "Income Tax Planner", "Bills & Notifications", "Investment Suggestions", "Income Tracker", "Debt Paydown Planner", "FIRE Retirement Advisor", "Receipt Scanner (OCR)", "AI Financial Advisor", "Family Workspace", "Bank Statement Parser", "Robo-Advisor Portfolio"],
            index=0
        )
        
        st.markdown("---")
        
        # Log out button at bottom
        if st.button("🚪 Log Out", type="secondary", use_container_width=True):
            del st.session_state['user_id']
            del st.session_state['username']
            st.toast("Logged out successfully!")
            st.rerun()
            
        st.markdown("---")
        st.markdown("""
        <div style='background-color: rgba(99, 102, 241, 0.06); border: 1px solid rgba(99, 102, 241, 0.15); border-radius: 8px; padding: 12px; font-size: 0.85rem; color: #9CA3AF; text-align: center;'>
            💡 <strong>Quick Tip:</strong> Use the <em>Bills planner</em> to activate Gmail/SMS due reminders!
        </div>
        """, unsafe_allow_html=True)

    # 6. Page routing based on menu choice
    if menu_selection == "Dashboard":
        page_dashboard.render_dashboard()
    elif menu_selection == "Expenses Tracker":
        page_expenses.render_expenses()
    elif menu_selection == "Budget & Net Worth":
        page_budget.render_budget()
    elif menu_selection == "Savings Tracker":
        page_savings.render_savings()
    elif menu_selection == "Investments & Deposits":
        page_investments.render_investments()
    elif menu_selection == "Liabilities & Insurances":
        page_liabilities.render_liabilities()
    elif menu_selection == "Income Tax Planner":
        page_tax.render_tax()
    elif menu_selection == "Bills & Notifications":
        page_bills.render_bills()
    elif menu_selection == "Investment Suggestions":
        page_suggestions.render_suggestions()
    elif menu_selection == "Income Tracker":
        page_income.render_income()
    elif menu_selection == "Debt Paydown Planner":
        page_debt_planner.render_debt_planner()
    elif menu_selection == "FIRE Retirement Advisor":
        page_fire.render_fire()
    elif menu_selection == "Receipt Scanner (OCR)":
        page_ocr.render_ocr()
    elif menu_selection == "AI Financial Advisor":
        page_ai_advisor.render_ai_advisor()
    elif menu_selection == "Family Workspace":
        page_family.render_family()
    elif menu_selection == "Bank Statement Parser":
        page_statement_parser.render_statement_parser()
    elif menu_selection == "Robo-Advisor Portfolio":
        page_robo_advisor.render_robo_advisor()
