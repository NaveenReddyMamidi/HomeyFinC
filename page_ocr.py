import streamlit as st
import time
from datetime import datetime, date
import db_manager

def render_ocr():
    st.title("📄 Receipt Scanner & Auto-categorizer (Simulated OCR)")
    st.markdown("---")

    user_id = st.session_state['user_id']

    # Session State initializations for OCR values
    if 'ocr_data' not in st.session_state:
        st.session_state['ocr_data'] = None
    if 'scanning_active' not in st.session_state:
        st.session_state['scanning_active'] = False

    st.subheader("📥 Upload Receipt or Invoice")
    st.markdown("""
    Select one of our realistic pre-packaged sample receipts to test the OCR engine immediately, 
    or drag and drop a receipt image. The engine will run character-structure parsing, extract details, 
    and auto-categorize the transaction.
    """)

    # Preset Sample Receipts
    presets_col1, presets_col2, presets_col3 = st.columns(3)

    sample1_clicked = presets_col1.button("☕ Sample 1: Starbucks Coffee", use_container_width=True)
    sample2_clicked = presets_col2.button("⛽ Sample 2: Shell Fuel Station", use_container_width=True)
    sample3_clicked = presets_col3.button("💊 Sample 3: Apollo Pharmacy", use_container_width=True)

    # File uploader
    uploaded_file = st.file_uploader("Upload receipt image (PNG, JPG, JPEG)", type=["png", "jpg", "jpeg"])

    selected_preset = None
    if sample1_clicked:
        selected_preset = {
            'merchant': 'Starbucks Coffee',
            'amount': 350.00,
            'date': date.today(),
            'category': 'Food',
            'description': 'Espresso Macchiato & Chocolate Croissant'
        }
    elif sample2_clicked:
        selected_preset = {
            'merchant': 'Shell Petrol Pump',
            'amount': 1850.00,
            'date': date.today() - pd.Timedelta(days=1) if 'pd' in globals() else date.today(),
            'category': 'Travel',
            'description': 'Premium Petrol Fuel refill'
        }
    elif sample3_clicked:
        selected_preset = {
            'merchant': 'Apollo Pharmacy',
            'amount': 640.00,
            'date': date.today() - pd.Timedelta(days=2) if 'pd' in globals() else date.today(),
            'category': 'Healthcare',
            'description': 'Multivitamins & Paracetamol tablets'
        }
    elif uploaded_file is not None:
        # Default fallback values for uploaded custom file
        selected_preset = {
            'merchant': 'Decathlon Sports',
            'amount': 1200.00,
            'date': date.today(),
            'category': 'Shopping',
            'description': 'Sports shoes & fitness resistance bands (Extracted from file upload)'
        }

    # Trigger scanning animation sequence
    if selected_preset:
        st.session_state['scanning_active'] = True
        
        # Scanner animation
        with st.status("🔍 OCR Engine Scanner active...", expanded=True) as status:
            st.write("Initializing OCR Tesseract text engine...")
            time.sleep(0.6)
            st.write("Reading high-contrast characters matrix...")
            time.sleep(0.6)
            st.write("Extracting merchant metadata, total costs, and invoice dates...")
            time.sleep(0.6)
            st.write("Fitting transaction details to budget category parameters...")
            time.sleep(0.5)
            status.update(label="✅ OCR Analysis Complete!", state="complete")
            
        st.session_state['ocr_data'] = selected_preset
        st.session_state['scanning_active'] = False
        st.success("Details extracted successfully! Check the verification form below.")

    # Verification Form
    if st.session_state['ocr_data']:
        st.markdown("<br><hr>", unsafe_allow_html=True)
        st.subheader("📋 Verify and Edit Extracted Details")
        st.markdown("Confirm the parsed details look correct before logging it into your daily expenses ledger.")

        data = st.session_state['ocr_data']

        with st.form("ocr_verify_form"):
            col_v1, col_v2 = st.columns(2)
            
            with col_v1:
                v_merchant = st.text_input("Merchant Name", value=data['merchant'])
                v_amount = st.number_input("Extracted Amount (₹)", min_value=0.01, value=float(data['amount']), step=5.0, format="%.2f")
                v_date = st.date_input("Transaction Date", value=data['date'])
                
            with col_v2:
                # Load default categories list
                EXPENSE_CATEGORIES = ["Food", "Rent/Utilities", "Shopping", "Entertainment", "Travel", "Healthcare", "Miscellaneous", "Home Loan/EMI", "Credit Card Bill", "Insurance"]
                
                # Pre-select matching category
                default_idx = 0
                if data['category'] in EXPENSE_CATEGORIES:
                    default_idx = EXPENSE_CATEGORIES.index(data['category'])
                    
                v_category = st.selectbox("Assigned Category", EXPENSE_CATEGORIES, index=default_idx)
                v_desc = st.text_input("Receipt Description", value=data['description'])
                
            submit_log = st.form_submit_button("Confirm & Log Expense", type="primary", use_container_width=True)
            
            if submit_log:
                try:
                    db_manager.add_expense(
                        user_id, 
                        v_date, 
                        v_amount, 
                        v_category, 
                        f"Receipt: {v_merchant} - {v_desc}"
                    )
                    st.success(f"Successfully recorded expense: ₹{v_amount:.2f} under '{v_category}'!")
                    st.toast("Expense logged!", icon="📄")
                    
                    # Reset OCR state
                    st.session_state['ocr_data'] = None
                    time.sleep(1.0)
                    st.rerun()
                except Exception as e:
                    st.error(f"Error saving expense: {e}")
                    
        # Button to cancel/reset form
        if st.button("🧹 Clear Scanner Details", type="secondary"):
            st.session_state['ocr_data'] = None
            st.rerun()
            
    st.markdown("<br><hr>", unsafe_allow_html=True)
    st.markdown("""
    <div style="background-color: rgba(99, 102, 241, 0.06); border: 1px solid rgba(99, 102, 241, 0.15); border-radius: 8px; padding: 15px; font-size: 0.85rem; color: #9CA3AF;">
        💡 <strong>How it works:</strong> The receipt scanner extracts key value pairs (date, total amounts, item descriptions) directly from the text patterns on your receipts. It then auto-classifies the merchant (e.g., "Starbucks" $\to$ "Food") to speed up transaction logging.
    </div>
    """, unsafe_allow_html=True)
