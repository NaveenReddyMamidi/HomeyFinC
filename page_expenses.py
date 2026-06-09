import streamlit as st
import pandas as pd
from datetime import datetime, date
import db_manager

def render_expenses():
    st.title("💸 Daily Expenses Tracker")
    st.markdown("---")

    user_id = st.session_state['user_id']

    # Defined default expense categories
    EXPENSE_CATEGORIES = [
        "Food", "Rent/Utilities", "Shopping", "Entertainment", 
        "Travel", "Healthcare", "Miscellaneous"
    ]

    col1, col2 = st.columns([1, 2])

    # 1. Add Expense Form
    with col1:
        st.subheader("Add New Expense")
        exp_date = st.date_input("Date", value=date.today())
        amount = st.number_input("Amount (₹)", min_value=0.01, step=5.0, format="%.2f")
        
        # Load user-specific categories dynamically from history
        db_cats = db_manager.get_user_expense_categories(user_id)
        default_cats = ["Food", "Rent/Utilities", "Shopping", "Entertainment", "Travel", "Healthcare", "Miscellaneous", "Home Loan/EMI", "Credit Card Bill", "Insurance"]
        all_cats = sorted(list(set(default_cats + db_cats)))
        
        category_selection = st.selectbox("Category", all_cats + ["+ Add Custom Category..."])
        
        category = category_selection
        if category_selection == "+ Add Custom Category...":
            custom_category_input = st.text_input("Enter Custom Category Name", placeholder="e.g. Education")
            category = custom_category_input.strip()
            
        description = st.text_input("Description / Notes", placeholder="e.g. Grocery store run")
        submit_btn = st.button("Record Expense", type="primary", use_container_width=True)
        
        if submit_btn:
            if not category:
                st.error("Please specify a category name.")
            elif amount > 0:
                try:
                    db_manager.add_expense(user_id, exp_date, amount, category, description)
                    st.success(f"Recorded expense: ₹{amount:.2f} for {category}!")
                    st.toast("Expense added successfully!", icon="💸")
                    st.rerun()
                except Exception as e:
                    st.error(f"Error saving expense: {e}")
            else:
                st.error("Please enter an amount greater than zero.")

        # 2. Bulk Upload CSV
        st.markdown("<br>", unsafe_allow_html=True)
        with st.expander("📥 Bulk Import Expenses (CSV)"):
            st.markdown("""
            Upload a CSV file with the following columns:
            `Date` (YYYY-MM-DD), `Amount`, `Category`, `Description`
            """)
            uploaded_file = st.file_uploader("Choose a CSV file", type="csv")
            if uploaded_file is not None:
                try:
                    df = pd.read_csv(uploaded_file)
                    required_cols = ['Date', 'Amount', 'Category', 'Description']
                    
                    # Check column names (case-insensitive)
                    df.columns = [c.strip().capitalize() for c in df.columns]
                    
                    if all(col in df.columns for col in required_cols):
                        success_count = 0
                        for _, row in df.iterrows():
                            # Parse date safely
                            try:
                                p_date = pd.to_datetime(row['Date']).date()
                            except:
                                p_date = date.today()
                                
                            p_amt = float(row['Amount'])
                            p_cat = str(row['Category'])
                            p_desc = str(row['Description'])
                            
                            # Validate category against list, default to Miscellaneous if unmatched
                            if p_cat not in EXPENSE_CATEGORIES:
                                p_cat = "Miscellaneous"

                            db_manager.add_expense(user_id, p_date, p_amt, p_cat, p_desc)
                            success_count += 1
                        
                        st.success(f"Successfully imported {success_count} expenses!")
                        st.toast(f"Imported {success_count} records!", icon="📥")
                        st.rerun()
                    else:
                        st.error(f"CSV must contain: {required_cols}")
                except Exception as e:
                    st.error(f"Error reading CSV: {e}")

    # 3. View & Filter Expenses
    with col2:
        st.subheader("Expense History")
        
        # Filters
        f_col1, f_col2, f_col3 = st.columns(3)
        with f_col1:
            start_date = st.date_input("Start Date", value=date.today() - pd.Timedelta(days=30))
        with f_col2:
            end_date = st.date_input("End Date", value=date.today())
        with f_col3:
            selected_category = st.selectbox("Filter Category", ["All"] + EXPENSE_CATEGORIES)

        cat_filter = None if selected_category == "All" else selected_category

        # Fetch filtered data
        expenses_data = db_manager.get_expenses(user_id, start_date, end_date, cat_filter)

        if not expenses_data:
            st.info("No expenses recorded for the selected filter range.")
        else:
            # Create DataFrame
            df_display = pd.DataFrame(expenses_data)
            df_display['expense_date'] = pd.to_datetime(df_display['expense_date']).dt.date
            
            # Format display table
            df_formatted = df_display[['id', 'expense_date', 'amount', 'category', 'description']].copy()
            df_formatted.columns = ['ID', 'Date', 'Amount (₹)', 'Category', 'Description']
            
            st.dataframe(
                df_formatted, 
                use_container_width=True, 
                hide_index=True,
                column_config={"Amount (₹)": st.column_config.NumberColumn(format="₹%.2f")}
            )
            
            total_filtered = df_display['amount'].astype(float).sum()
            st.write(f"**Total Spending in Filter Range:** `₹{total_filtered:,.2f}`")

            # 4. Delete selection
            st.markdown("<br>", unsafe_allow_html=True)
            st.markdown("---")
            st.markdown("#### Delete an Expense")
            delete_col1, delete_col2 = st.columns([2, 1])
            
            with delete_col1:
                # Create dropdown of recent expenses
                options_list = []
                for exp in expenses_data[:20]: # show top 20 for deletion
                    options_list.append(
                        (exp['id'], f"ID: {exp['id']} | {exp['expense_date']} | ₹{float(exp['amount']):.2f} | {exp['category']} - {exp['description'][:20]}")
                    )
                
                exp_to_delete = st.selectbox(
                    "Select expense to remove", 
                    options=options_list, 
                    format_func=lambda x: x[1] if x else "Select..."
                )
            
            with delete_col2:
                st.markdown("<div style='height: 28px;'></div>", unsafe_allow_html=True)
                delete_btn = st.button("Delete Expense", type="secondary")
                if delete_btn and exp_to_delete:
                    db_manager.delete_expense(user_id, exp_to_delete[0])
                    st.success(f"Deleted expense record successfully!")
                    st.toast("Expense deleted!", icon="🗑️")
                    st.rerun()
