import streamlit as st
import requests
import os
from datetime import datetime, date
import db_manager

def render_message_with_sql(content, role):
    import re
    if role != "assistant":
        st.markdown(content)
        return

    pattern = r'```sql_query\s*(.*?)\s*```'
    parts = re.split(pattern, content, flags=re.DOTALL)
    for idx, part in enumerate(parts):
        if idx % 2 == 0:
            if part.strip():
                st.markdown(part)
        else:
            sql = part.strip()
            st.markdown(f"🔍 *Live Database Query:* `{sql}`")
            try:
                results = db_manager.execute_readonly_query(sql)
                if results:
                    import pandas as pd
                    df = pd.DataFrame(results)
                    for col in df.columns:
                        if 'date' in col.lower():
                            try:
                                df[col] = pd.to_datetime(df[col]).dt.strftime('%Y-%m-%d')
                            except:
                                pass
                    st.dataframe(df, use_container_width=True)
                else:
                    st.info("No records found matching this query.")
            except Exception as e:
                st.error(f"Failed to execute query: {e}")

def get_financial_context(user_id):
    """Aggregates all user financial data to construct a context model for the AI."""
    try:
        savings = db_manager.get_savings(user_id)
        loans = db_manager.get_loans(user_id)
        credit_cards = db_manager.get_credit_cards(user_id)
        insurances = db_manager.get_insurances(user_id)
        ppf = db_manager.get_ppf_accounts(user_id)
        ssy = db_manager.get_ssy_accounts(user_id)
        fds = db_manager.get_fixed_deposits(user_id)
        home_assets = db_manager.get_home_assets(user_id)
        budgets = db_manager.get_monthly_budgets(user_id)
        expenses = db_manager.get_expenses(user_id)
        income = db_manager.get_income(user_id)
    except:
        return "No financial ledger data found."

    # Calculations
    exclude_cats = ('Public Provident Fund (PPF)', 'Sukanya Samriddhi Yojana (SSY)', 'Fixed/Recurring Deposit', 'Provident Fund (PF)')
    total_liquid_savings = sum(float(s['amount']) for s in savings if s['category'] not in exclude_cats)
    total_pf = sum(float(s['amount']) for s in savings if s['category'] == 'Provident Fund (PF)')
    total_ppf = sum(float(a['current_balance']) for a in ppf)
    total_ssy = sum(float(a['current_balance']) for a in ssy)
    total_fds = sum(float(fd['current_balance']) for fd in fds)

    total_assets_val = 0.0
    for asset in home_assets:
        price = float(asset['purchase_price'])
        rate = float(asset['depreciation_rate'])
        is_app = bool(asset.get('is_appreciating', False))
        override = asset.get('market_value_override')
        p_date = asset['purchase_date']
        if isinstance(p_date, str):
            p_date = datetime.strptime(p_date, "%Y-%m-%d").date()
        if override is not None:
            current_val = float(override)
        else:
            days_elapsed = (date.today() - p_date).days
            years_elapsed = max(0.0, days_elapsed / 365.25)
            if is_app:
                current_val = price * ((1.0 + rate / 100.0) ** years_elapsed)
            else:
                current_val = price * ((1.0 - rate / 100.0) ** years_elapsed)
        total_assets_val += current_val

    total_assets = total_liquid_savings + total_pf + total_ppf + total_fds + total_ssy + total_assets_val
    total_loans_outstanding = sum(float(l['outstanding_amount']) for l in loans)
    total_cc_outstanding = sum(float(c['outstanding_balance']) for c in credit_cards)
    total_liabilities = total_loans_outstanding + total_cc_outstanding
    net_worth = total_assets - total_liabilities

    # Current month cash flow
    today = date.today()
    this_month_start = date(today.year, today.month, 1)
    expenses_this_month = sum(float(e['amount']) for e in expenses if e['expense_date'] >= this_month_start)
    income_this_month = sum(float(i['amount']) for i in income if i['income_date'] >= this_month_start)
    savings_this_month = sum(float(s['amount']) for s in savings if s['savings_date'] >= this_month_start)

    # Format summaries
    budgets_str = ", ".join([f"{b['category']}: Limit ₹{float(b['monthly_limit']):,.0f}" for b in budgets])
    loans_str = ", ".join([f"{l['loan_name']}: Balance ₹{float(l['outstanding_amount']):,.0f} (EMI ₹{float(l['monthly_emi']):,.0f}, Rate {float(l['interest_rate'])}%)" for l in loans])
    cards_str = ", ".join([f"{c['card_name']}: Balance ₹{float(c['outstanding_balance']):,.0f} / Limit ₹{float(c['credit_limit']):,.0f}" for c in credit_cards])

    context = f"""
    The user is named {st.session_state['username'].capitalize()}.
    Here is their current financial summary (Rupiah/Rupee ₹ denotes currency):
    - Current Net Worth: ₹{net_worth:,.2f}
    - Total Assets: ₹{total_assets:,.2f}
      - Liquid Savings & Cash: ₹{total_liquid_savings:,.2f}
      - PF: ₹{total_pf:,.2f} | PPF: ₹{total_ppf:,.2f} | SSY: ₹{total_ssy:,.2f} | FD/RD: ₹{total_fds:,.2f}
      - Home Assets Valuation: ₹{total_assets_val:,.2f}
    - Total Outstanding Liabilities: ₹{total_liabilities:,.2f}
      - Loans: [{loans_str}]
      - Credit Cards: [{cards_str}]
    - Cash Flow This Month:
      - Total Earning (Income): ₹{income_this_month:,.2f}
      - Total Spending (Expenses): ₹{expenses_this_month:,.2f}
      - Total Saving Deposits: ₹{savings_this_month:,.2f}
    - Configured Budget Limits: [{budgets_str}]
    """
    return context

def call_gemini_api(prompt, api_key, system_instruction):
    """Execute direct REST request to Gemini Generative AI API."""
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}"
    headers = {"Content-Type": "application/json"}
    payload = {
        "contents": [
            {
                "parts": [{"text": prompt}]
            }
        ],
        "systemInstruction": {
            "parts": [{"text": system_instruction}]
        }
    }
    try:
        response = requests.post(url, headers=headers, json=payload, timeout=15)
        if response.status_code == 200:
            res_json = response.json()
            return res_json['candidates'][0]['content']['parts'][0]['text']
        else:
            return f"❌ API Error: Received status code {response.status_code} - {response.text}"
    except Exception as e:
        return f"❌ Request Exception: {e}"

def render_suggestions_from_ai(api_key, context):
    """Queries Gemini automatically to give 3 bulleted quick suggestions on load."""
    system_inst = "You are a concise financial advisory agent. Keep suggestions limited to 3 bullets, short, professional, and actionable."
    prompt = f"Given this financial context, suggest exactly three short action items for the user:\n{context}"
    return call_gemini_api(prompt, api_key, system_inst)

def render_ai_advisor():
    st.title("🤖 AI Financial Advisor Chatbot")
    st.markdown("---")

    user_id = st.session_state['user_id']
    username = st.session_state['username']

    # Handle API Key discovery: check Env first, then Session State
    api_key = os.getenv("GEMINI_API_KEY")
    
    if not api_key:
        # Prompt user to input API Key in sidebar if missing in Env
        with st.sidebar:
            st.markdown("🔑 **Gemini API Setup**")
            input_key = st.text_input("Enter Gemini API Key", type="password", placeholder="AI key starting with AIza...")
            if input_key:
                api_key = input_key
                st.session_state['gemini_api_key'] = input_key
            else:
                if 'gemini_api_key' in st.session_state:
                    api_key = st.session_state['gemini_api_key']

    if not api_key:
        st.warning("⚠️ **Gemini API Key missing:** In order to use the AI Financial Advisor, please configure the `GEMINI_API_KEY` inside the `.env` file or enter it in the sidebar.")
        st.markdown("""
        How to get a free Gemini API Key:
        1. Go to [Google AI Studio](https://aistudio.google.com/).
        2. Log in with your Google Account and click **Get API Key**.
        3. Copy the key and paste it in the sidebar box to begin.
        """)
        return

    # Chat history state initialization
    if 'chat_history' not in st.session_state:
        st.session_state['chat_history'] = [
            {"role": "assistant", "content": f"Hello {username.capitalize()}! I have analyzed your assets, expenses, savings, and budgets. Ask me anything about your financial stats, investment strategies, or how to reach your targets."}
        ]

    # Gather fresh context
    financial_context = get_financial_context(user_id)

    # Context display
    with st.expander("👁️ View Financial Context Fed to AI"):
        st.text(financial_context)

    # Display chat logs
    for msg in st.session_state['chat_history']:
        with st.chat_message(msg["role"]):
            render_message_with_sql(msg["content"], msg["role"])

    # User chat input
    user_input = st.chat_input("Ask a financial question...")

    if user_input:
        # 1. Display user query
        with st.chat_message("user"):
            st.write(user_input)
        st.session_state['chat_history'].append({"role": "user", "content": user_input})

        # 2. Query Gemini
        system_instruction = f"""
        You are the HomeyFinC AI Financial Advisor. You are a certified professional household financial planner.
        You are consulting {username.capitalize()}. Here is their active portfolio context:
        {financial_context}

        Provide objective, professional, constructive, and actionable financial planning advice.
        Keep answers clear, concise, and structured with markdown. Do not recommend highly speculative/risky investments.
        Always refer to their specific numbers (e.g. net worth, monthly spending, loan amounts) when giving insights.

        --- SECURE DATABASE QUERYING ---
        You have read-only access to the user's local database tables to display real-time lists or answer questions.
        If the user asks to see a list, table, summary, or details of their expenses, savings, bills, loans, cards, goals, assets, or budgets:
        You MUST write a PostgreSQL SELECT query to fetch the requested data.
        You MUST wrap the query EXACTLY inside a ```sql_query ... ``` code fence.
        Do NOT write any insert, update, delete, or modify queries. Only SELECT is allowed.

        DATABASE SCHEMA:
        - expenses: id (int), user_id (int), expense_date (date), amount (numeric), category (varchar), description (text)
        - savings: id (int), user_id (int), savings_date (date), amount (numeric), category (varchar), description (text)
        - savings_goals: id (int), user_id (int), goal_name (varchar), target_amount (numeric), target_date (date), current_amount (numeric)
        - bills: id (int), user_id (int), bill_name (varchar), amount (numeric), due_date (date), category (varchar), status (varchar - 'Pending' or 'Paid')
        - loans: id (int), user_id (int), loan_name (varchar), principal_amount (numeric), interest_rate (numeric), monthly_emi (numeric), outstanding_amount (numeric), years_left (int), start_date (date)
        - credit_cards: id (int), user_id (int), card_name (varchar), credit_limit (numeric), outstanding_balance (numeric), due_date (date)
        - fixed_deposits: id (int), user_id (int), bank_name (varchar), deposit_type (varchar - 'FD' or 'RD'), principal_amount (numeric), interest_rate (numeric), tenure_months (int), opening_date (date), current_balance (numeric), status (varchar - 'Active' or 'Matured')
        - ssy_accounts: id (int), user_id (int), child_name (varchar), child_dob (date), opening_date (date), initial_balance (numeric)
        - ppf_accounts: id (int), user_id (int), account_name (varchar), opening_date (date), initial_balance (numeric), current_balance (numeric)
        - home_assets: id (int), user_id (int), asset_name (varchar), category (varchar), purchase_date (date), purchase_price (numeric), depreciation_rate (numeric), is_appreciating (boolean), market_value_override (numeric)
        - monthly_budgets: id (int), user_id (int), category (varchar), monthly_limit (numeric)

        CRITICAL SECURITY CONSTRAINT:
        You MUST filter every query by the user's ID using 'WHERE user_id = {user_id}'. Never query without this filter.
        For example: SELECT bill_name, amount, due_date FROM bills WHERE user_id = {user_id} AND status = 'Pending' ORDER BY due_date ASC;
        
        Write the query cleanly, select descriptive columns, and format currency or dates nicely in your explanation if needed.
        """

        with st.chat_message("assistant"):
            with st.spinner("Analyzing portfolio & generating advice..."):
                ai_response = call_gemini_api(user_input, api_key, system_instruction)
                render_message_with_sql(ai_response, "assistant")
                
        st.session_state['chat_history'].append({"role": "assistant", "content": ai_response})
