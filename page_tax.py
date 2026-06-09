import streamlit as st
import pandas as pd
from datetime import datetime, date
import db_manager

def calculate_new_regime_tax(gross_income):
    """Calculates tax under the New Tax Regime (latest slabs)."""
    std_deduction = 75000.00
    taxable_income = max(0.0, gross_income - std_deduction)
    
    tax = 0.0
    slabs = [
        (300000, 0.00),
        (700000, 0.05),
        (1000000, 0.10),
        (1200000, 0.15),
        (1500000, 0.20),
        (float('inf'), 0.30)
    ]
    
    prev_limit = 0.0
    breakdown = []
    
    for limit, rate in slabs:
        if taxable_income > prev_limit:
            taxable_in_slab = min(taxable_income - prev_limit, limit - prev_limit)
            slab_tax = taxable_in_slab * rate
            tax += slab_tax
            if taxable_in_slab > 0:
                breakdown.append({
                    "Slab": f"₹{int(prev_limit/100000)}L - ₹{int(limit/100000)}L" if limit != float('inf') else f"Above ₹{int(prev_limit/100000)}L",
                    "Rate": f"{int(rate*100)}%",
                    "Income in Slab": taxable_in_slab,
                    "Tax (₹)": slab_tax
                })
            prev_limit = limit
        else:
            break
            
    # Section 87A Tax Rebate for taxable income up to ₹7 Lakhs (Tax is zero)
    # Note: New regime offers rebate if taxable income is <= 7 Lakhs (excluding standard deduction, i.e., gross <= 7.75L)
    if taxable_income <= 700000.00:
        rebate = tax
        tax = 0.0
    else:
        rebate = 0.0
        
    # Health & Education Cess: 4%
    cess = tax * 0.04
    total_tax = tax + cess
    
    return total_tax, taxable_income, rebate, cess, pd.DataFrame(breakdown)

def calculate_old_regime_tax(gross_income, deductions_80c, deductions_80d, home_loan_sec24, other_exemptions):
    """Calculates tax under the Old Tax Regime."""
    std_deduction = 50000.00
    # Cap deductions as per standard tax laws
    cap_80c = min(150000.00, deductions_80c)
    cap_80d = min(25000.00, deductions_80d) # standard self limit
    cap_sec24 = min(200000.00, home_loan_sec24)
    
    total_deductions = std_deduction + cap_80c + cap_80d + cap_sec24 + other_exemptions
    taxable_income = max(0.0, gross_income - total_deductions)
    
    tax = 0.0
    slabs = [
        (250000, 0.00),
        (500000, 0.05),
        (1000000, 0.20),
        (float('inf'), 0.30)
    ]
    
    prev_limit = 0.0
    breakdown = []
    
    for limit, rate in slabs:
        if taxable_income > prev_limit:
            taxable_in_slab = min(taxable_income - prev_limit, limit - prev_limit)
            slab_tax = taxable_in_slab * rate
            tax += slab_tax
            if taxable_in_slab > 0:
                breakdown.append({
                    "Slab": f"₹{prev_limit/100000:.1f}L - ₹{limit/100000:.1f}L" if limit != float('inf') else f"Above ₹{prev_limit/100000:.1f}L",
                    "Rate": f"{int(rate*100)}%",
                    "Income in Slab": taxable_in_slab,
                    "Tax (₹)": slab_tax
                })
            prev_limit = limit
        else:
            break
            
    # Section 87A Tax Rebate for taxable income up to ₹5 Lakhs under Old Regime
    if taxable_income <= 500000.00:
        rebate = tax
        tax = 0.0
    else:
        rebate = 0.0
        
    # Health & Education Cess: 4%
    cess = tax * 0.04
    total_tax = tax + cess
    
    return total_tax, taxable_income, rebate, cess, pd.DataFrame(breakdown), total_deductions

def render_tax():
    st.title("🛡️ Income Tax Optimization Planner")
    st.markdown("---")
    
    user_id = st.session_state['user_id']
    
    # 1. Fetch active user tax deductions from DB
    try:
        db_deductions = db_manager.get_user_tax_deductions(user_id)
    except Exception as e:
        db_deductions = {
            "pf": 0.0, "ssy": 0.0, "ppf": 0.0, "life_insurance": 0.0,
            "total_80c_gross": 0.0, "total_80c_eligible": 0.0,
            "health_insurance_80d": 0.0, "health_insurance_80d_eligible": 0.0
        }
        st.warning(f"Failed to aggregate deductions from ledger: {e}")

    col1, col2 = st.columns([1.1, 2])
    
    with col1:
        st.subheader("Income & Deductions Form")
        st.caption("Define your annual gross earnings. Section 80C and 80D values below are auto-fetched from your savings ledger and active insurance plans.")
        
        gross_salary = st.number_input("Annual Gross Income (₹)", min_value=0.0, value=1200000.0, step=50000.0, format="%.2f")
        
        st.markdown("**Section 80C Deductions (Auto-fetched & Manual Override)**")
        pf_contrib = st.number_input("Provident Fund (PF) (₹)", min_value=0.0, value=float(db_deductions['pf']), step=1000.0)
        ppf_contrib = st.number_input("Public Provident Fund (PPF) (₹)", min_value=0.0, value=float(db_deductions['ppf']), step=1000.0)
        ssy_contrib = st.number_input("Sukanya Samriddhi Yojana (SSY) (₹)", min_value=0.0, value=float(db_deductions['ssy']), step=1000.0)
        life_ins_contrib = st.number_input("Life Insurance Premium (₹)", min_value=0.0, value=float(db_deductions['life_insurance']), step=1000.0)
        
        other_80c = st.number_input("Other 80C (ELSS, NSC, etc.) (₹)", min_value=0.0, value=0.0, step=5000.0)
        
        calculated_80c = pf_contrib + ppf_contrib + ssy_contrib + life_ins_contrib + other_80c
        st.info(f"**Total Section 80C:** ₹{calculated_80c:,.2f} (Capped at ₹1,50,000.00 in calculation)")
        
        st.markdown("**Other Deductions (Applicable for Old Regime only)**")
        health_ins = st.number_input("Section 80D (Health Insurance) (₹)", min_value=0.0, value=float(db_deductions['health_insurance_80d']), step=500.0, help="Capped at ₹25,000.00")
        home_loan_sec24 = st.number_input("Section 24(b) (Home Loan Interest) (₹)", min_value=0.0, value=0.0, step=10000.0, help="Capped at ₹2,000,000.00")
        other_exemptions = st.number_input("Other HRA / LTA / Allowances (₹)", min_value=0.0, value=0.0, step=5000.0)

    with col2:
        st.subheader("Tax Regime Comparison")
        
        # Calculate Taxes
        tax_new, taxable_new, rebate_new, cess_new, df_breakdown_new = calculate_new_regime_tax(gross_salary)
        tax_old, taxable_old, rebate_old, cess_old, df_breakdown_old, total_ded_old = calculate_old_regime_tax(
            gross_salary, calculated_80c, health_ins, home_loan_sec24, other_exemptions
        )
        
        # Recommendation Banner
        savings_diff = abs(tax_old - tax_new)
        if tax_new < tax_old:
            st.success(f"💡 **Recommendation:** The **New Tax Regime** is more beneficial for you. You save **₹{savings_diff:,.2f}** in tax liabilities!")
        elif tax_old < tax_new:
            st.success(f"💡 **Recommendation:** The **Old Tax Regime** is more beneficial for you. You save **₹{savings_diff:,.2f}** in tax liabilities!")
        else:
            st.info("💡 **Recommendation:** Both tax regimes result in the same tax liability for your income bracket.")
            
        # Display side by side cards
        card_col1, card_col2 = st.columns(2)
        
        # New Regime Card
        with card_col1:
            st.markdown(f"""
            <div style='background-color: #171E2E; padding: 18px; border-radius: 10px; border: 1px solid {"#6366F1" if tax_new <= tax_old else "rgba(255,255,255,0.05)"}; text-align: center;'>
                <span style='color: #9CA3AF; text-transform: uppercase; font-size: 0.8rem; font-weight: bold;'>New Tax Regime</span><br>
                <strong style='color: #F3F4F6; font-size: 1.85rem;'>₹{tax_new:,.2f}</strong><br>
                <span style='font-size: 0.85rem; color: #9CA3AF;'>Taxable Income: ₹{taxable_new:,.0f}</span><br>
                <span style='font-size: 0.85rem; color: #9CA3AF;'>Standard Deduction: ₹75,000</span>
            </div>
            """, unsafe_allow_html=True)
            
        # Old Regime Card
        with card_col2:
            st.markdown(f"""
            <div style='background-color: #171E2E; padding: 18px; border-radius: 10px; border: 1px solid {"#6366F1" if tax_old < tax_new else "rgba(255,255,255,0.05)"}; text-align: center;'>
                <span style='color: #9CA3AF; text-transform: uppercase; font-size: 0.8rem; font-weight: bold;'>Old Tax Regime</span><br>
                <strong style='color: #F3F4F6; font-size: 1.85rem;'>₹{tax_old:,.2f}</strong><br>
                <span style='font-size: 0.85rem; color: #9CA3AF;'>Taxable Income: ₹{taxable_old:,.0f}</span><br>
                <span style='font-size: 0.85rem; color: #9CA3AF;'>Total Deductions: ₹{total_ded_old:,.0f}</span>
            </div>
            """, unsafe_allow_html=True)
            
        st.markdown("<br>", unsafe_allow_html=True)
        
        # Slabs breakdown tabs
        breakdown_tabs = st.tabs(["📊 New Regime Slabs", "📊 Old Regime Slabs"])
        
        with breakdown_tabs[0]:
            st.markdown("##### New Regime Tax Slab Distribution")
            if df_breakdown_new.empty:
                st.info("Tax is Nil under the New Regime (due to rebate or income below limits).")
            else:
                st.dataframe(
                    df_breakdown_new.style.format({
                        "Income in Slab": "₹{:,.2f}",
                        "Tax (₹)": "₹{:,.2f}"
                    }),
                    use_container_width=True,
                    hide_index=True
                )
            st.caption("Standard deduction of ₹75,000 has been deducted. Section 87A rebate applies if net taxable income is below ₹7,000,000. Cess is 4%.")

        with breakdown_tabs[1]:
            st.markdown("##### Old Regime Tax Slab Distribution")
            if df_breakdown_old.empty:
                st.info("Tax is Nil under the Old Regime (due to rebate or income below limits).")
            else:
                st.dataframe(
                    df_breakdown_old.style.format({
                        "Income in Slab": "₹{:,.2f}",
                        "Tax (₹)": "₹{:,.2f}"
                    }),
                    use_container_width=True,
                    hide_index=True
                )
            st.caption("Standard deduction of ₹50,000 and eligible Section 80C/80D/24(b) deductions have been subtracted. Cess is 4%.")

    # --- DYNAMIC TAX SAVER ADVISOR ---
    st.markdown("---")
    st.subheader("💡 Dynamic Tax Saver Advisor")
    
    # Calculate optimized old regime tax
    opt_tax_old, opt_taxable_old, _, _, _, _ = calculate_old_regime_tax(
        gross_salary, 150000.00, 25000.00, home_loan_sec24, other_exemptions
    )
    
    # Gaps
    gap_80c = max(0.0, 150000.00 - calculated_80c)
    gap_80d = max(0.0, 25000.00 - health_ins)
    
    # Determine current best tax
    current_best_tax = min(tax_old, tax_new)
    
    # Calculate tax savings for Old Regime highest slab
    # Find highest slab rate under current Old Regime
    if taxable_old > 1000000:
        highest_rate = 0.30
        highest_slab_desc = "30% bracket"
    elif taxable_old > 500000:
        highest_rate = 0.20
        highest_slab_desc = "20% bracket"
    elif taxable_old > 250000:
        highest_rate = 0.05
        highest_slab_desc = "5% bracket"
    else:
        highest_rate = 0.0
        highest_slab_desc = "0% bracket"

    total_potential_savings = (gap_80c + gap_80d) * highest_rate * 1.04
    
    # Render layout
    t_col1, t_col2 = st.columns([1, 1])
    
    with t_col1:
        st.markdown("#### 🎯 Investment Gap Analysis")
        st.markdown(f"Your highest tax rate under the Old Regime is **{highest_slab_desc}** (inclusive of cess).")
        
        # Section 80C Progress
        progress_80c = min(1.0, calculated_80c / 150000.00)
        st.markdown(f"**Section 80C Deductions:** ₹{calculated_80c:,.2f} / ₹1,50,000.00")
        st.progress(progress_80c)
        if gap_80c > 0:
            st.warning(f"⚠️ You have a gap of **₹{gap_80c:,.2f}** to maximize Section 80C.")
        else:
            st.success("🎉 Section 80C is fully maximized!")
            
        # Section 80D Progress
        progress_80d = min(1.0, health_ins / 25000.00)
        st.markdown(f"**Section 80D Deductions (Health Insurance):** ₹{health_ins:,.2f} / ₹25,000.00")
        st.progress(progress_80d)
        if gap_80d > 0:
            st.warning(f"⚠️ You have a gap of **₹{gap_80d:,.2f}** to maximize Section 80D.")
        else:
            st.success("🎉 Section 80D is fully maximized!")
            
    with t_col2:
        st.markdown("#### 🚀 Actionable Advice Cards")
        
        if total_potential_savings > 0 and highest_rate > 0:
            if opt_tax_old < current_best_tax:
                st.info(f"💡 **Opportunity:** If you maximize your Section 80C and 80D deductions, your Old Regime tax would fall to **₹{opt_tax_old:,.2f}**, saving you **₹{current_best_tax - opt_tax_old:,.2f}** compared to your current best option!")
            
            # Advice Card 1: 80C
            if gap_80c > 0:
                potential_80c_saving = gap_80c * highest_rate * 1.04
                st.markdown(f"""
                <div style="background-color: #1A2238; border-left: 4px solid #F59E0B; padding: 12px; border-radius: 6px; margin-bottom: 12px;">
                    <strong style="color: #F59E0B;">Section 80C Action Plan</strong><br>
                    <span style="font-size: 0.9rem; color: #F3F4F6;">
                        Invest <strong>₹{gap_80c:,.2f}</strong> more in tax-saving instruments (PPF, ELSS mutual funds, National Savings Certificate, or NPS) to save up to <strong>₹{potential_80c_saving:,.2f}</strong> under the Old Regime.
                    </span>
                </div>
                """, unsafe_allow_html=True)
                
            # Advice Card 2: 80D
            if gap_80d > 0:
                potential_80d_saving = gap_80d * highest_rate * 1.04
                st.markdown(f"""
                <div style="background-color: #1A2238; border-left: 4px solid #3B82F6; padding: 12px; border-radius: 6px; margin-bottom: 12px;">
                    <strong style="color: #3B82F6;">Section 80D Action Plan</strong><br>
                    <span style="font-size: 0.9rem; color: #F3F4F6;">
                        Buy health insurance premiums for yourself/spouse/children or claim up to ₹5,000 for preventive health checkups to utilize the remaining <strong>₹{gap_80d:,.2f}</strong> limit and save <strong>₹{potential_80d_saving:,.2f}</strong> in tax.
                    </span>
                </div>
                """, unsafe_allow_html=True)
        else:
            if highest_rate == 0:
                st.success("💡 Your taxable income is within the tax rebate threshold, so no further tax savings are necessary!")
            else:
                st.success("🎉 You have fully maximized all available tax-saving investment brackets! Your portfolio is perfectly tax-optimized under the Old Regime.")
