import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, date
import db_manager
import ml_models
import calendar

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

def render_budget_progress(category, spent, limit):
    pct = (spent / limit * 100) if limit > 0 else 0.0
    
    # Select color and glow effect based on percentage
    if pct < 80:
        bar_color = "#10B981"  # Emerald Green
        glow_style = ""
        status_text = "Safe"
        text_color = "#10B981"
    elif pct <= 100:
        bar_color = "#F59E0B"  # Amber Yellow
        glow_style = ""
        status_text = "Warning"
        text_color = "#F59E0B"
    else:
        bar_color = "#EF4444"  # Red
        glow_style = "box-shadow: 0 0 8px #EF4444;"
        status_text = "Over Budget"
        text_color = "#EF4444"
        
    width_pct = min(100.0, pct)
    
    st.markdown(f"""
    <div style="background: rgba(23, 30, 46, 0.85); border: 1px solid rgba(255, 255, 255, 0.05); border-radius: 12px; padding: 18px; margin-bottom: 15px; box-shadow: 0 4px 15px rgba(0,0,0,0.15);">
        <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px;">
            <div>
                <span style="font-weight: 700; font-size: 1.1rem; color: #F3F4F6;">{category}</span>
                <span style="margin-left: 8px; font-size: 0.8rem; font-weight: 600; padding: 2px 6px; border-radius: 4px; background: rgba({(239, 68, 68, 0.15) if pct > 100 else ((245, 158, 11, 0.15) if pct >= 80 else (16, 185, 129, 0.15))}); color: {text_color};">
                    {status_text}
                </span>
            </div>
            <div style="text-align: right;">
                <span style="font-size: 0.95rem; color: #F3F4F6; font-weight: 600;">₹{spent:,.2f}</span>
                <span style="font-size: 0.85rem; color: #9CA3AF;"> / ₹{limit:,.2f} ({pct:.1f}%)</span>
            </div>
        </div>
        <div style="background: rgba(255, 255, 255, 0.05); border-radius: 9999px; height: 10px; overflow: hidden; width: 100%;">
            <div style="background: {bar_color}; width: {width_pct}%; height: 100%; border-radius: 9999px; {glow_style} transition: width 0.5s ease-in-out;"></div>
        </div>
    </div>
    """, unsafe_allow_html=True)

def render_budget():
    st.title("📊 Budget & Net Worth Tracker")
    st.markdown("---")

    user_id = st.session_state['user_id']
    
    # 3 Tabs
    tab1, tab2, tab3 = st.tabs(["📊 Spending Budgets", "🏡 Home Assets", "💰 Net Worth Calculator"])
    
    # ==================== TAB 1: SPENDING BUDGETS ====================
    with tab1:
        st.subheader("Monthly Spending Limits")
        st.markdown("""
        Define monthly spending limits for your expense categories. 
        Track your actual spending against these limits in real-time.
        """)
        
        b_col1, b_col2 = st.columns([1, 2])
        
        with b_col1:
            st.markdown("#### Set / Update Category Budget")
            
            # Fetch categories dynamically from history & defaults
            try:
                db_cats = db_manager.get_user_expense_categories(user_id)
            except:
                db_cats = []
            default_cats = ["Food", "Rent/Utilities", "Shopping", "Entertainment", "Travel", "Healthcare", "Miscellaneous", "Home Loan/EMI", "Credit Card Bill", "Insurance"]
            all_cats = sorted(list(set(default_cats + db_cats)))
            
            with st.form("set_budget_form", clear_on_submit=True):
                category_selection = st.selectbox("Expense Category", all_cats + ["+ Add Custom Category..."])
                
                custom_cat = ""
                if category_selection == "+ Add Custom Category...":
                    custom_cat = st.text_input("Custom Category Name", placeholder="e.g. Education")
                
                limit_amt = st.number_input("Monthly Budget Limit (₹)", min_value=100.0, step=500.0, format="%.2f")
                submit_budget = st.form_submit_button("Save Budget Limit", type="primary", use_container_width=True)
                
                if submit_budget:
                    target_category = custom_cat.strip() if category_selection == "+ Add Custom Category..." else category_selection
                    if not target_category:
                        st.error("Please specify a category name.")
                    elif limit_amt > 0:
                        try:
                            db_manager.set_monthly_budget(user_id, target_category, limit_amt)
                            st.success(f"Set budget limit of ₹{limit_amt:,.2f} for '{target_category}'!")
                            st.toast("Budget updated!", icon="📊")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Error setting budget: {e}")
                    else:
                        st.error("Please enter a valid limit amount.")
            
            # Budget Deletion
            try:
                current_budgets = db_manager.get_monthly_budgets(user_id)
            except:
                current_budgets = []
                
            if current_budgets:
                st.markdown("<br>", unsafe_allow_html=True)
                st.markdown("---")
                st.markdown("#### Remove a Budget Limit")
                with st.form("delete_budget_form"):
                    bud_to_del = st.selectbox("Select budget to remove", [b['category'] for b in current_budgets])
                    submit_del = st.form_submit_button("Delete Budget Limit", type="secondary", use_container_width=True)
                    if submit_del:
                        try:
                            db_manager.delete_monthly_budget(user_id, bud_to_del)
                            st.success(f"Removed budget for '{bud_to_del}'")
                            st.toast("Budget deleted!", icon="🗑️")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Error: {e}")

        with b_col2:
            st.markdown("#### Monthly Utilization Tracker & Predictive Alerts")
            
            # Get expenses this month
            today = date.today()
            this_month_start = date(today.year, today.month, 1)
            elapsed_days = max(1, today.day)
            total_days = calendar.monthrange(today.year, today.month)[1]
            
            try:
                expenses_this_month = db_manager.get_expenses(user_id, start_date=this_month_start)
            except:
                expenses_this_month = []
                
            # Aggregate expenses by category
            actual_spent = {}
            for exp in expenses_this_month:
                cat = exp['category']
                amt = float(exp['amount'])
                actual_spent[cat] = actual_spent.get(cat, 0.0) + amt
                
            if not current_budgets:
                st.info("No budgets configured yet. Setup category spending limits on the left!")
            else:
                total_budget_limit = 0.0
                total_budget_spent = 0.0
                
                # Render progress bars and predictive warnings
                for b in current_budgets:
                    cat = b['category']
                    limit = float(b['monthly_limit'])
                    spent = actual_spent.get(cat, 0.0)
                    
                    total_budget_limit += limit
                    total_budget_spent += spent
                    
                    render_budget_progress(cat, spent, limit)
                    
                    # Compute spending daily rate and projection
                    daily_rate = spent / elapsed_days
                    projected_spend = daily_rate * total_days
                    
                    # Predictive alerts
                    if spent < limit and projected_spend > limit:
                         st.warning(f"⏳ **{cat} Projection Warning**: Based on your daily run-rate, you are projected to reach **₹{projected_spend:,.2f}** this month, exceeding your limit by **₹{projected_spend - limit:,.2f}**.")
                    elif spent >= limit:
                         st.error(f"🚨 **{cat} Alert**: You have already exceeded your limit by **₹{spent - limit:,.2f}**!")
                
                # Render overall budget status card
                overall_pct = (total_budget_spent / total_budget_limit * 100) if total_budget_limit > 0 else 0.0
                overall_color = "#10B981" if overall_pct < 80 else ("#F59E0B" if overall_pct <= 100 else "#EF4444")
                
                st.markdown(f"""
                <div style="background: rgba(99, 102, 241, 0.08); border: 1px solid rgba(99, 102, 241, 0.2); border-radius: 12px; padding: 20px; margin-top: 25px; text-align: center;">
                    <span style="color: #9CA3AF; font-size: 0.9rem; font-weight: 600; text-transform: uppercase;">Total Budget Utilization</span>
                    <h2 style="color: #F3F4F6; margin: 10px 0; font-size: 1.8rem;">₹{total_budget_spent:,.2f} Spent / ₹{total_budget_limit:,.2f} Limit</h2>
                    <span style="color: {overall_color}; font-weight: 700; font-size: 1.1rem;">{overall_pct:.1f}% Utilized</span>
                </div>
                """, unsafe_allow_html=True)
                
            # Check for unbudgeted spending
            unbudgeted_cats = []
            for cat, spent in actual_spent.items():
                if cat not in [b['category'] for b in current_budgets] and spent > 0:
                    unbudgeted_cats.append((cat, spent))
                    
            if unbudgeted_cats:
                st.markdown("<br>", unsafe_allow_html=True)
                with st.expander("⚠️ Unbudgeted Category Spending Detected"):
                    st.markdown("These categories have expenses recorded this month but have no budget limit set:")
                    for cat, spent in sorted(unbudgeted_cats, key=lambda x: x[1], reverse=True):
                        st.markdown(f"- **{cat}**: spent `₹{spent:,.2f}` this month (Configure a limit on the left to track this).")

    # ==================== TAB 2: HOME ASSETS ====================
    with tab2:
        st.subheader("Physical Assets Portfolio")
        st.markdown("""
        Register household assets (vehicles, gold, electronics, real estate, appliances) 
        and calculate their dynamically adjusted values. Real estate and gold can be marked to **appreciate** over time, 
        and you can manually **override market valuations** in real-time.
        """)
        
        a_col1, a_col2 = st.columns([1, 2])
        
        with a_col1:
            st.markdown("#### Register New Asset")
            with st.form("add_asset_form", clear_on_submit=True):
                asset_name = st.text_input("Asset Name", placeholder="e.g. Gold Coins (10g)")
                asset_cat = st.selectbox("Asset Category", ["Vehicle", "Electronics", "Gold/Jewelry", "Real Estate", "Appliances", "Furniture", "Other"])
                purchase_date = st.date_input("Purchase Date", value=date.today())
                purchase_price = st.number_input("Purchase Price (₹)", min_value=1.0, step=1000.0, format="%.2f")
                depreciation_rate = st.number_input("Annual Appreciation/Depreciation Rate (%)", min_value=0.0, max_value=99.0, value=10.0, step=0.5, format="%.2f")
                is_appreciating = st.checkbox("Appreciating Asset?", value=False, help="Check this for assets like real estate or gold that increase in value.")
                
                initial_override = st.number_input("Manual Valuation Override (₹) (Optional)", min_value=0.0, value=0.0, step=5000.0, help="Specify current market value if you want to bypass standard rates.")
                
                submit_asset = st.form_submit_button("Record Asset Details", type="primary", use_container_width=True)
                if submit_asset:
                    if len(asset_name.strip()) > 0 and purchase_price > 0:
                        try:
                            override_val = initial_override if initial_override > 0 else None
                            db_manager.add_home_asset(
                                user_id, asset_name, asset_cat, purchase_date, 
                                purchase_price, depreciation_rate, is_appreciating, override_val
                            )
                            st.success(f"Successfully registered asset '{asset_name}'!")
                            st.toast("Asset registered!", icon="🏡")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Error registering asset: {e}")
                    else:
                        st.error("Please enter a valid asset name and purchase price.")
                        
        with a_col2:
            st.markdown("#### Registered Assets Portfolio")
            
            try:
                assets = db_manager.get_home_assets(user_id)
            except:
                assets = []
                
            if not assets:
                st.info("No physical assets registered yet. Setup your assets on the left!")
            else:
                total_original_price = 0.0
                total_current_value = 0.0
                
                for idx, asset in enumerate(assets):
                    asset_id = asset['id']
                    cat = asset['category']
                    price = float(asset['purchase_price'])
                    rate = float(asset['depreciation_rate'])
                    is_app = bool(asset.get('is_appreciating', False))
                    override = asset.get('market_value_override')
                    
                    p_date = asset['purchase_date']
                    if isinstance(p_date, str):
                        p_date = datetime.strptime(p_date, "%Y-%m-%d").date()
                        
                    days_elapsed = (date.today() - p_date).days
                    years_elapsed = max(0.0, days_elapsed / 365.25)
                    
                    if override is not None:
                        current_val = float(override)
                        dep_val = price - current_val
                    else:
                        if is_app:
                            current_val = price * ((1.0 + rate / 100.0) ** years_elapsed)
                            dep_val = current_val - price
                        else:
                            current_val = price * ((1.0 - rate / 100.0) ** years_elapsed)
                            dep_val = price - current_val
                    
                    total_original_price += price
                    total_current_value += current_val
                    
                    # Icons map
                    icons = {
                        "Vehicle": "🚗",
                        "Electronics": "💻",
                        "Gold/Jewelry": "💍",
                        "Real Estate": "🏠",
                        "Appliances": "📺",
                        "Furniture": "🛋️",
                        "Other": "📦"
                    }
                    icon = icons.get(cat, "📦")
                    
                    # Formulate display text
                    if override is not None:
                        dep_label = "Value Variance"
                        dep_color = "#10B981" if dep_val <= 0 else "#EF4444"
                        dep_display = f"₹{abs(dep_val):,.2f} {'Gain' if dep_val <= 0 else 'Loss'} (Override)"
                        sub_tag = "<span style='color: #8B5CF6; font-size: 0.8rem; font-weight: bold;'>⚠️ MANUAL OVERRIDE</span>"
                    elif is_app:
                        dep_label = "Appreciation"
                        dep_color = "#10B981"
                        dep_display = f"+₹{dep_val:,.2f} ({rate}% p.a.)"
                        sub_tag = "<span style='color: #10B981; font-size: 0.8rem; font-weight: bold;'>📈 APPRECIATING</span>"
                    else:
                        dep_label = "Depreciation"
                        dep_color = "#EF4444"
                        dep_display = f"-₹{dep_val:,.2f} ({rate}% p.a.)"
                        sub_tag = "<span style='color: #9CA3AF; font-size: 0.8rem; font-weight: bold;'>📉 DEPRECIATING</span>"
                    
                    st.markdown(f"""
                    <div style="background: rgba(23, 30, 46, 0.85); border: 1px solid rgba(255, 255, 255, 0.05); border-radius: 12px; padding: 18px; margin-bottom: 8px; box-shadow: 0 4px 15px rgba(0,0,0,0.15);">
                        <div style="display: flex; justify-content: space-between; align-items: start;">
                            <div>
                                <span style="font-size: 1.4rem; margin-right: 8px;">{icon}</span>
                                <strong style="font-size: 1.15rem; color: #F3F4F6;">{asset['asset_name']}</strong> &nbsp;{sub_tag}<br>
                                <span style="color: #9CA3AF; font-size: 0.85rem; margin-left: 32px;">{cat}</span>
                            </div>
                            <div style="text-align: right;">
                                <span style="color: #9CA3AF; font-size: 0.8rem; font-weight: 600; text-transform: uppercase;">Valuation</span><br>
                                <strong style="color: #10B981; font-size: 1.2rem;">₹{current_val:,.2f}</strong>
                            </div>
                        </div>
                        <div style="display: grid; grid-template-columns: repeat(4, 1fr); gap: 15px; margin-top: 15px; padding-top: 12px; border-top: 1px solid rgba(255,255,255,0.05); font-size: 0.85rem;">
                            <div>
                                <span style="color: #9CA3AF;">Purchase Price</span><br>
                                <strong style="color: #F3F4F6;">₹{price:,.2f}</strong>
                            </div>
                            <div>
                                <span style="color: #9CA3AF;">Purchase Date</span><br>
                                <strong style="color: #F3F4F6;">{p_date}</strong>
                            </div>
                            <div>
                                <span style="color: #9CA3AF;">Age Elapsed</span><br>
                                <strong style="color: #F59E0B;">{years_elapsed:.1f} Years</strong>
                            </div>
                            <div>
                                <span style="color: #9CA3AF;">{dep_label}</span><br>
                                <strong style="color: {dep_color};">{dep_display}</strong>
                            </div>
                        </div>
                    </div>
                    """, unsafe_allow_html=True)
                    
                    # Update Override & Delete Action Columns
                    opt_col1, opt_col2 = st.columns([4, 2])
                    
                    with opt_col1:
                        # Value override expander form
                        with st.expander(f"⚙️ Value Override"):
                            with st.form(f"override_form_{asset_id}"):
                                new_val = st.number_input("Current Valuation Override (₹)", min_value=0.0, value=float(override) if override is not None else current_val, step=5000.0)
                                act_c1, act_c2 = st.columns(2)
                                sub_o = act_c1.form_submit_button("Set Override", type="primary", use_container_width=True)
                                clear_o = act_c2.form_submit_button("Clear", type="secondary", use_container_width=True)
                                
                                if sub_o:
                                    try:
                                        db_manager.update_home_asset_market_value(user_id, asset_id, new_val)
                                        st.toast(f"Valuation override applied for {asset['asset_name']}!", icon="⚙️")
                                        st.rerun()
                                    except Exception as e:
                                        st.error(str(e))
                                if clear_o:
                                    try:
                                        db_manager.update_home_asset_market_value(user_id, asset_id, None)
                                        st.toast("Manual override cleared!", icon="🧹")
                                        st.rerun()
                                    except Exception as e:
                                        st.error(str(e))
                                        
                    with opt_col2:
                        st.markdown("<div style='height: 5px;'></div>", unsafe_allow_html=True)
                        if st.button("🗑️ Delete Asset", key=f"del_asset_{asset_id}", use_container_width=True):
                            try:
                                db_manager.delete_home_asset(user_id, asset_id)
                                st.toast("Asset removed!", icon="🗑️")
                                st.rerun()
                            except Exception as e:
                                st.error(f"Error: {e}")
                                
                    st.markdown("<div style='height: 15px;'></div>", unsafe_allow_html=True)
                
                # Portfolio stats summary
                total_gain_loss = total_current_value - total_original_price
                gl_color = "#10B981" if total_gain_loss >= 0 else "#EF4444"
                gl_label = "Total Growth" if total_gain_loss >= 0 else "Total Depreciation"
                
                st.markdown(f"""
                <div style="background: rgba(99, 102, 241, 0.08); border: 1px solid rgba(99, 102, 241, 0.2); border-radius: 12px; padding: 20px; margin-top: 25px; text-align: center;">
                    <span style="color: #9CA3AF; font-size: 0.9rem; font-weight: 600; text-transform: uppercase;">Home Assets Valuation</span>
                    <h2 style="color: #F3F4F6; margin: 10px 0; font-size: 1.8rem;">Current: ₹{total_current_value:,.2f} / Original: ₹{total_original_price:,.2f}</h2>
                    <span style="color: {gl_color}; font-weight: 700; font-size: 1.1rem;">{gl_label}: {'+' if total_gain_loss >= 0 else ''}₹{total_gain_loss:,.2f}</span>
                </div>
                """, unsafe_allow_html=True)

    # ==================== TAB 3: NET WORTH CALCULATOR ====================
    with tab3:
        st.subheader("Net Worth Balance Sheet")
        st.markdown("""
        Net Worth is calculated as: **Total Assets** (Cash Savings, FDs, PPF, SSY, Depreciated Home Assets) 
        minus **Total Liabilities** (Outstanding Loans, Credit Card Bills).
        """)
        
        # 1. Fetch data for Net Worth calculation
        try:
            savings = db_manager.get_savings(user_id)
        except:
            savings = []
            
        try:
            ppf_accounts = db_manager.get_ppf_accounts(user_id)
        except:
            ppf_accounts = []
            
        try:
            ssy_accounts = db_manager.get_ssy_accounts(user_id)
        except:
            ssy_accounts = []
            
        try:
            fixed_deposits = db_manager.get_fixed_deposits(user_id)
        except:
            fixed_deposits = []
            
        try:
            home_assets = db_manager.get_home_assets(user_id)
        except:
            home_assets = []
            
        try:
            loans = db_manager.get_loans(user_id)
        except:
            loans = []
            
        try:
            credit_cards = db_manager.get_credit_cards(user_id)
        except:
            credit_cards = []

        # 2. Compute individual components
        exclude_cats = ('Public Provident Fund (PPF)', 'Sukanya Samriddhi Yojana (SSY)', 'Fixed/Recurring Deposit', 'Provident Fund (PF)')
        total_general_savings = sum(float(s['amount']) for s in savings if s['category'] not in exclude_cats)
        total_pf = sum(float(s['amount']) for s in savings if s['category'] == 'Provident Fund (PF)')
        total_ppf = sum(float(a['current_balance']) for a in ppf_accounts)
        total_ssy = sum(float(a['current_balance']) for a in ssy_accounts)
        total_fds = sum(float(fd['current_balance']) for fd in fixed_deposits)
        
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
            
        total_assets = total_general_savings + total_pf + total_ppf + total_ssy + total_fds + total_assets_val
        
        total_loans = sum(float(l['outstanding_amount']) for l in loans)
        total_cc = sum(float(cc['outstanding_balance']) for cc in credit_cards)
        total_liabilities = total_loans + total_cc
        
        net_worth = total_assets - total_liabilities
        
        # 3. Large Net Worth KPI display
        net_worth_color = "#10B981" if net_worth >= 0 else "#EF4444"
        glow_color = "rgba(16, 185, 129, 0.15)" if net_worth >= 0 else "rgba(239, 68, 68, 0.15)"
        border_color = "rgba(16, 185, 129, 0.3)" if net_worth >= 0 else "rgba(239, 68, 68, 0.3)"

        st.markdown(f"""
        <div style="background: rgba(23, 30, 46, 0.9); border: 2px solid {border_color}; border-radius: 16px; padding: 30px; text-align: center; box-shadow: 0 8px 32px {glow_color}; backdrop-filter: blur(12px); margin-bottom: 30px;">
            <span style="font-size: 1rem; color: #9CA3AF; font-weight: 600; text-transform: uppercase; letter-spacing: 0.1em;">Estimated Net Worth</span>
            <h1 style="color: {net_worth_color}; font-size: 3.5rem; font-weight: 800; margin: 10px 0;">₹{net_worth:,.2f}</h1>
            <div style="display: flex; justify-content: center; gap: 40px; margin-top: 15px; font-size: 1.1rem;">
                <div>
                    <span style="color: #9CA3AF;">Total Assets</span><br>
                    <strong style="color: #10B981;">₹{total_assets:,.2f}</strong>
                </div>
                <div style="border-left: 1px solid rgba(255,255,255,0.1); height: 40px;"></div>
                <div>
                    <span style="color: #9CA3AF;">Total Liabilities</span><br>
                    <strong style="color: #EF4444;">₹{total_liabilities:,.2f}</strong>
                </div>
            </div>
        </div>
        """, unsafe_allow_html=True)
        
        # 4. Details Breakdown Columns
        d_col1, d_col2 = st.columns(2)
        
        with d_col1:
            st.markdown(f"""
            <div style="background: rgba(16, 185, 129, 0.05); border: 1px solid rgba(16, 185, 129, 0.15); border-radius: 12px; padding: 20px;">
                <h4 style="color: #10B981; margin-top: 0px; font-weight: 700; border-bottom: 1px solid rgba(16,185,129,0.15); padding-bottom: 8px;">💰 Assets Breakdown</h4>
                <div style="display: flex; justify-content: space-between; padding: 10px 0; border-bottom: 1px solid rgba(255,255,255,0.05);">
                    <span style="color: #F3F4F6;">Ledger Savings & Deposits</span>
                    <strong style="color: #F3F4F6;">₹{total_general_savings:,.2f}</strong>
                </div>
                <div style="display: flex; justify-content: space-between; padding: 10px 0; border-bottom: 1px solid rgba(255,255,255,0.05);">
                    <span style="color: #F3F4F6;">Provident Fund (PF)</span>
                    <strong style="color: #F3F4F6;">₹{total_pf:,.2f}</strong>
                </div>
                <div style="display: flex; justify-content: space-between; padding: 10px 0; border-bottom: 1px solid rgba(255,255,255,0.05);">
                    <span style="color: #F3F4F6;">Public Provident Fund (PPF)</span>
                    <strong style="color: #F3F4F6;">₹{total_ppf:,.2f}</strong>
                </div>
                <div style="display: flex; justify-content: space-between; padding: 10px 0; border-bottom: 1px solid rgba(255,255,255,0.05);">
                    <span style="color: #F3F4F6;">Sukanya Samriddhi Yojana (SSY)</span>
                    <strong style="color: #F3F4F6;">₹{total_ssy:,.2f}</strong>
                </div>
                <div style="display: flex; justify-content: space-between; padding: 10px 0; border-bottom: 1px solid rgba(255,255,255,0.05);">
                    <span style="color: #F3F4F6;">FD & RD Accounts</span>
                    <strong style="color: #F3F4F6;">₹{total_fds:,.2f}</strong>
                </div>
                <div style="display: flex; justify-content: space-between; padding: 10px 0;">
                    <span style="color: #F3F4F6;">Valued Home Assets</span>
                    <strong style="color: #F3F4F6;">₹{total_assets_val:,.2f}</strong>
                </div>
                <div style="display: flex; justify-content: space-between; padding: 15px 0 0 0; border-top: 1px solid rgba(16,185,129,0.3); margin-top: 10px; font-size: 1.1rem;">
                    <strong style="color: #10B981;">Total Assets</strong>
                    <strong style="color: #10B981;">₹{total_assets:,.2f}</strong>
                </div>
            </div>
            """, unsafe_allow_html=True)
            
        with d_col2:
            st.markdown(f"""
            <div style="background: rgba(239, 68, 68, 0.05); border: 1px solid rgba(239, 68, 68, 0.15); border-radius: 12px; padding: 20px;">
                <h4 style="color: #EF4444; margin-top: 0px; font-weight: 700; border-bottom: 1px solid rgba(239,68,68,0.15); padding-bottom: 8px;">💳 Liabilities Breakdown</h4>
                <div style="display: flex; justify-content: space-between; padding: 10px 0; border-bottom: 1px solid rgba(255,255,255,0.05);">
                    <span style="color: #F3F4F6;">Outstanding Loans & Mortgages</span>
                    <strong style="color: #F3F4F6;">₹{total_loans:,.2f}</strong>
                </div>
                <div style="display: flex; justify-content: space-between; padding: 10px 0;">
                    <span style="color: #F3F4F6;">Credit Card Outstanding Balances</span>
                    <strong style="color: #F3F4F6;">₹{total_cc:,.2f}</strong>
                </div>
                <div style="display: flex; justify-content: space-between; padding: 15px 0 0 0; border-top: 1px solid rgba(239,68,68,0.3); margin-top: 130px; font-size: 1.1rem;">
                    <strong style="color: #EF4444;">Total Liabilities</strong>
                    <strong style="color: #EF4444;">₹{total_liabilities:,.2f}</strong>
                </div>
            </div>
            """, unsafe_allow_html=True)
            
        # 5. ML Growth Projections
        st.markdown("<br><br>", unsafe_allow_html=True)
        st.subheader("📈 12-Month Net Worth Projections (ML Forecasting)")
        st.markdown("""
        Using weekly historical transaction data and current balances, 
        a Linear Regression model predicts the future trajectory of your Net Worth.
        """)
        
        try:
            forecast_results = ml_models.forecast_net_worth(
                savings, loans, credit_cards, home_assets, 
                ppf_accounts, ssy_accounts, fixed_deposits
            )
            df_proj = forecast_results['data']
            slope = forecast_results['slope']
            forecast_12m = forecast_results['forecast_12m']
            
            # Line Chart showing Net Worth history and forecast
            fig_proj = go.Figure()
            
            df_hist_plot = df_proj[df_proj['Type'] == 'Historical']
            fig_proj.add_trace(go.Scatter(
                x=df_hist_plot['Date'], y=df_hist_plot['Net Worth'],
                mode='lines+markers', name='Historical Net Worth',
                line=dict(color='#6366F1', width=3),
                fill='tozeroy', fillcolor='rgba(99, 102, 241, 0.05)'
            ))
            
            df_fore_plot = df_proj[df_proj['Type'] == 'Forecasted']
            # Prepend the last historical point to forecast to make it a continuous line
            last_hist = df_hist_plot.iloc[-1:]
            df_fore_plot = pd.concat([last_hist, df_fore_plot], ignore_index=True)
            
            fig_proj.add_trace(go.Scatter(
                x=df_fore_plot['Date'], y=df_fore_plot['Net Worth'],
                mode='lines', name='Projected Forecast',
                line=dict(color='#10B981', width=3, dash='dash')
            ))
            
            fig_proj.update_layout(
                title="Net Worth Growth Projection Timeline",
                height=350,
                hovermode="x unified",
                margin=dict(l=10, r=10, t=40, b=10)
            )
            st.plotly_chart(style_plotly_chart(fig_proj), use_container_width=True)
            
            # Projection summary metric cards
            col_p1, col_p2 = st.columns(2)
            with col_p1:
                trend_text = "Increasing (Positive)" if slope >= 0 else "Decreasing (Negative)"
                trend_color = "green" if slope >= 0 else "red"
                st.markdown(f"""
                <div style='background-color: rgba(99,102,241,0.05); padding: 15px; border-radius: 10px; border: 1px solid rgba(99,102,241,0.15);'>
                    <span style='color: #9CA3AF; font-size: 0.85rem; font-weight: 600; text-transform: uppercase;'>PROJECTION TREND</span><br>
                    <strong style='color: #F3F4F6; font-size: 1.15rem;'>{trend_text}</strong><br>
                    <span style='color: {trend_color}; font-size: 0.85rem; font-weight: bold;'>Slope: {'+' if slope >= 0 else ''}₹{slope:,.2f} per week</span>
                </div>
                """, unsafe_allow_html=True)
            with col_p2:
                st.markdown(f"""
                <div style='background-color: rgba(16,185,129,0.05); padding: 15px; border-radius: 10px; border: 1px solid rgba(16,185,129,0.15);'>
                    <span style='color: #9CA3AF; font-size: 0.85rem; font-weight: 600; text-transform: uppercase;'>ESTIMATED NET WORTH IN 12 MONTHS</span><br>
                    <strong style='color: #10B981; font-size: 1.25rem;'>₹{forecast_12m:,.2f}</strong><br>
                    <span style='color: #9CA3AF; font-size: 0.85rem;'>Estimated Change: {'+' if forecast_12m - net_worth >= 0 else ''}₹{forecast_12m - net_worth:,.2f}</span>
                </div>
                """, unsafe_allow_html=True)
        except Exception as e:
            st.warning(f"Unable to generate financial forecasting: {e}")
            
        # 6. Charts Section
        st.markdown("<br><br>", unsafe_allow_html=True)
        st.subheader("📊 Asset Allocation & Debt-to-Asset Ratio")
        
        c_col1, c_col2 = st.columns(2)
        
        with c_col1:
            if total_assets > 0:
                asset_labels = ['General Savings', 'Provident Fund (PF)', 'PPF', 'SSY', 'FD & RD', 'Home Assets']
                asset_values = [total_general_savings, total_pf, total_ppf, total_ssy, total_fds, total_assets_val]
                
                asset_alloc = [(l, v) for l, v in zip(asset_labels, asset_values) if v > 0]
                if asset_alloc:
                    labels, values = zip(*asset_alloc)
                    fig_assets = go.Figure(data=[go.Pie(
                        labels=labels,
                        values=values,
                        hole=0.4,
                        marker_colors=['#6366F1', '#8B5CF6', '#EC4899', '#F59E0B', '#10B981', '#3B82F6']
                    )])
                    fig_assets.update_layout(
                        title="Asset Allocation Breakdown",
                        height=300,
                        margin=dict(l=10, r=10, t=40, b=10),
                        legend=dict(orientation="h", yanchor="bottom", y=-0.3, xanchor="center", x=0.5)
                    )
                    st.plotly_chart(style_plotly_chart(fig_assets), use_container_width=True)
                else:
                    st.warning("No asset balances to display allocation chart.")
            else:
                st.warning("No asset balances to display allocation chart.")
                
        with c_col2:
            if total_assets > 0 or total_liabilities > 0:
                fig_ratio = go.Figure(data=[go.Pie(
                    labels=['Total Assets', 'Total Liabilities'],
                    values=[total_assets, total_liabilities],
                    hole=0.4,
                    marker_colors=['#10B981', '#EF4444']
                )])
                
                debt_asset_ratio = (total_liabilities / total_assets * 100) if total_assets > 0 else 100.0
                
                fig_ratio.update_layout(
                    title=f"Assets vs Liabilities Ratio (Debt-to-Asset: {debt_asset_ratio:.1f}%)",
                    height=300,
                    margin=dict(l=10, r=10, t=40, b=10),
                    legend=dict(orientation="h", yanchor="bottom", y=-0.3, xanchor="center", x=0.5)
                )
                st.plotly_chart(style_plotly_chart(fig_ratio), use_container_width=True)
            else:
                st.warning("No financial assets/liabilities to display ratio chart.")
