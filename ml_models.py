import pandas as pd
import numpy as np
from sklearn.linear_model import LinearRegression
from datetime import datetime, timedelta
import streamlit as st

@st.cache_data
def forecast_expenses(expenses_list, forecast_days=30):
    """
    Forecast future expenses based on historical data.
    Aggregates expenses by day/week, fits a Linear Regression model,
    and returns historical and forecasted expense data.
    """
    if not expenses_list or len(expenses_list) < 5:
        # Not enough data to train a reliable model, return simple metrics
        return None, "Not enough data points (need at least 5 expenses) to perform machine learning forecasting."

    # Convert to DataFrame
    df = pd.DataFrame(expenses_list)
    df['expense_date'] = pd.to_datetime(df['expense_date'])
    df['amount'] = df['amount'].astype(float)

    # Group by date to get daily totals
    daily_df = df.groupby('expense_date')['amount'].sum().reset_index()
    daily_df = daily_df.sort_values('expense_date')

    # Fill missing dates with 0 to make a continuous time series
    r = pd.date_range(start=daily_df['expense_date'].min(), end=daily_df['expense_date'].max())
    daily_df = daily_df.set_index('expense_date').reindex(r, fill_value=0.0).rename_axis('expense_date').reset_index()

    # Aggregate weekly to reduce noise
    daily_df['week'] = daily_df['expense_date'].dt.to_period('W').dt.start_time
    weekly_df = daily_df.groupby('week')['amount'].sum().reset_index()
    weekly_df = weekly_df.sort_values('week')

    # Fit linear regression model
    # X will be the number of weeks since start
    weekly_df['time_index'] = np.arange(len(weekly_df))
    
    X = weekly_df[['time_index']].values
    y = weekly_df['amount'].values

    model = LinearRegression()
    model.fit(X, y)

    # Predict the next 4 weeks
    last_week_idx = weekly_df['time_index'].max()
    future_time_indices = np.array([[last_week_idx + i] for i in range(1, 6)])
    future_predictions = model.predict(future_time_indices)
    
    # Clip negative predictions to 0
    future_predictions = np.clip(future_predictions, 0, None)

    # Create future dates dataframe
    last_week_date = weekly_df['week'].max()
    future_dates = [last_week_date + timedelta(weeks=i) for i in range(1, 6)]

    forecast_df = pd.DataFrame({
        'week': future_dates,
        'amount': future_predictions,
        'type': 'Forecasted'
    })

    historical_df = weekly_df[['week', 'amount']].copy()
    historical_df['type'] = 'Historical'

    combined_df = pd.concat([historical_df, forecast_df], ignore_index=True)
    
    # Calculate monthly projection (approx 4.3 weeks)
    monthly_projection = float(np.sum(model.predict(np.array([[last_week_idx + i] for i in range(1, 5)]))))
    monthly_projection = max(0.0, monthly_projection)

    return {
        'data': combined_df,
        'monthly_projection': monthly_projection,
        'slope': float(model.coef_[0]), # Positive means expenses are increasing, negative means decreasing
    }, None

@st.cache_data
def project_savings_growth(current_savings, monthly_savings_rate, annual_return_rate=0.05, years=5):
    """
    Project savings growth over N years using compound interest simulation.
    Compounded monthly.
    Formula: A = P(1 + r/n)^(nt) + PMT * [((1 + r/n)^(nt) - 1) / (r/n)]
    """
    months = years * 12
    r_monthly = annual_return_rate / 12.0

    dates = []
    amounts = []
    start_date = datetime.today()

    running_total = float(current_savings)
    monthly_deposit = float(monthly_savings_rate)

    # Initial state
    dates.append(start_date)
    amounts.append(running_total)

    for month in range(1, months + 1):
        # Apply monthly interest first, then add savings deposit
        running_total = running_total * (1 + r_monthly) + monthly_deposit
        date_at_month = start_date + timedelta(days=month * 30.4375) # Approx month length
        dates.append(date_at_month)
        amounts.append(running_total)

    df = pd.DataFrame({
        'Date': dates,
        'Projected Savings': amounts
    })
    return df

def detect_expense_anomalies(expenses_list):
    """
    Detect statistical anomalies in expenses.
    If an expense amount is > mean + 2 * std for its category, it is flagged.
    Requires at least 3 transactions in a category to be flagged.
    """
    if not expenses_list or len(expenses_list) < 5:
        return []

    df = pd.DataFrame(expenses_list)
    df['amount'] = df['amount'].astype(float)
    
    anomalies = []
    
    # Group by category
    categories = df['category'].unique()
    for cat in categories:
        cat_df = df[df['category'] == cat]
        if len(cat_df) < 3:
            continue  # Not enough points in this category to establish baseline
            
        mean = cat_df['amount'].mean()
        std = cat_df['amount'].std()
        
        # Avoid division by zero or flagging standard items when std is very tiny
        if std < 10.0:
            std = 10.0
            
        threshold = mean + 2.0 * std
        
        # Check for individual transactions exceeding the threshold
        for _, row in cat_df.iterrows():
            if row['amount'] > threshold:
                anomalies.append({
                    'id': int(row['id']),
                    'expense_date': row['expense_date'],
                    'category': row['category'],
                    'amount': float(row['amount']),
                    'description': row['description'],
                    'category_mean': float(mean),
                    'category_std': float(std),
                    'z_score': float((row['amount'] - mean) / std)
                })
                
    # Sort anomalies by how anomalous they are (z_score descending)
    anomalies.sort(key=lambda x: x['z_score'], reverse=True)
    return anomalies

@st.cache_data
def forecast_net_worth(savings, loans, credit_cards, home_assets, ppf_accounts, ssy_accounts, fixed_deposits, forecast_months=12):
    """
    Reconstructs weekly Net Worth history for the past 12 weeks,
    fits a Linear Regression model, and forecasts Net Worth weekly
    for the next 12 months (52 weeks).
    """
    import pandas as pd
    import numpy as np
    from sklearn.linear_model import LinearRegression
    from datetime import date, timedelta, datetime
    
    today = date.today()
    weeks_history = 12
    history_records = []
    
    # Helper to parse date
    def parse_dt(d):
        if isinstance(d, str):
            return datetime.strptime(d, "%Y-%m-%d").date()
        return d

    # Pre-parse dates in datasets
    for s in savings:
        s['parsed_date'] = parse_dt(s['savings_date'])
    for l in loans:
        l['parsed_date'] = parse_dt(l['start_date'])
    for a in home_assets:
        a['parsed_date'] = parse_dt(a['purchase_date'])
    for p in ppf_accounts:
        p['parsed_date'] = parse_dt(p['opening_date'])
    for ssy in ssy_accounts:
        ssy['parsed_date'] = parse_dt(ssy['opening_date'])
    for fd in fixed_deposits:
        fd['parsed_date'] = parse_dt(fd['opening_date'])

    # Reconstruct historical Net Worth week-by-week
    for w in range(weeks_history):
        target_date = today - timedelta(weeks=w)
        
        # A. Calculate General Savings & PF at target_date
        exclude_cats = ('Public Provident Fund (PPF)', 'Sukanya Samriddhi Yojana (SSY)', 'Fixed/Recurring Deposit', 'Provident Fund (PF)')
        
        curr_gen_sav = sum(float(s['amount']) for s in savings if s['category'] not in exclude_cats)
        sav_after_dt = sum(float(s['amount']) for s in savings if s['category'] not in exclude_cats and s['parsed_date'] > target_date)
        gen_savings_hist = curr_gen_sav - sav_after_dt
        
        curr_pf = sum(float(s['amount']) for s in savings if s['category'] == 'Provident Fund (PF)')
        pf_after_dt = sum(float(s['amount']) for s in savings if s['category'] == 'Provident Fund (PF)' and s['parsed_date'] > target_date)
        pf_hist = curr_pf - pf_after_dt
        
        # B. PPF historical balance
        total_curr_ppf = sum(float(p['current_balance']) for p in ppf_accounts if p['parsed_date'] <= target_date)
        ppf_deposits_after = sum(float(s['amount']) for s in savings if s['category'] == 'Public Provident Fund (PPF)' and s['parsed_date'] > target_date)
        ppf_hist = max(0.0, total_curr_ppf - ppf_deposits_after)
        
        # C. SSY historical balance
        total_curr_ssy = sum(float(s['current_balance']) for s in ssy_accounts if ssy['parsed_date'] <= target_date)
        ssy_deposits_after = sum(float(s['amount']) for s in savings if s['category'] == 'Sukanya Samriddhi Yojana (SSY)' and s['parsed_date'] > target_date)
        ssy_hist = max(0.0, total_curr_ssy - ssy_deposits_after)
        
        # D. FD/RD historical balance
        total_curr_fds = sum(float(fd['current_balance']) for fd in fixed_deposits if fd['parsed_date'] <= target_date)
        fd_deposits_after = sum(float(s['amount']) for s in savings if s['category'] == 'Fixed/Recurring Deposit' and s['parsed_date'] > target_date)
        fds_hist = max(0.0, total_curr_fds - fd_deposits_after)
        
        # E. Home Assets historical valuation
        assets_hist = 0.0
        for asset in home_assets:
            if asset['parsed_date'] <= target_date:
                # If there's a market override, use it as current but for historical we can compute mathematical value at target_date
                price = float(asset['purchase_price'])
                rate = float(asset['depreciation_rate'])
                is_app = bool(asset.get('is_appreciating', False))
                
                days_elapsed = (target_date - asset['parsed_date']).days
                years_elapsed = max(0.0, days_elapsed / 365.25)
                
                if is_app:
                    val_at_dt = price * ((1.0 + rate / 100.0) ** years_elapsed)
                else:
                    val_at_dt = price * ((1.0 - rate / 100.0) ** years_elapsed)
                assets_hist += val_at_dt

        total_assets_hist = gen_savings_hist + pf_hist + ppf_hist + ssy_hist + fds_hist + assets_hist
        
        # F. Loans historical outstanding
        loans_hist = 0.0
        for l in loans:
            if l['parsed_date'] <= target_date:
                # Estimate outstanding at target_date: current outstanding + EMI * (months elapsed between target_date and today)
                months_in_past = (w * 7.0) / 30.4375
                emi = float(l['monthly_emi'])
                original = float(l['principal_amount'])
                current_outstanding = float(l['outstanding_amount'])
                
                estimated_past_outstanding = min(original, current_outstanding + (emi * months_in_past))
                loans_hist += estimated_past_outstanding
                
        # G. Credit Cards historical outstanding
        total_curr_cc = sum(float(cc['outstanding_balance']) for cc in credit_cards)
        cc_hist = total_curr_cc
        
        total_liabilities_hist = loans_hist + cc_hist
        nw_hist = total_assets_hist - total_liabilities_hist
        
        history_records.append({
            'Date': target_date,
            'Net Worth': nw_hist,
            'Assets': total_assets_hist,
            'Liabilities': total_liabilities_hist,
            'Type': 'Historical'
        })
        
    df_hist = pd.DataFrame(history_records)
    df_hist = df_hist.iloc[::-1].reset_index(drop=True)
    
    df_hist['time_index'] = np.arange(len(df_hist))
    X = df_hist[['time_index']].values
    y = df_hist['Net Worth'].values
    
    model = LinearRegression()
    model.fit(X, y)
    
    last_idx = df_hist['time_index'].max()
    future_weeks = 52
    future_time_indices = np.array([[last_idx + i] for i in range(1, future_weeks + 1)])
    future_predictions = model.predict(future_time_indices)
    
    future_dates = [today + timedelta(weeks=i) for i in range(1, future_weeks + 1)]
    slope = float(model.coef_[0])
    
    future_records = []
    curr_assets = df_hist.loc[last_idx, 'Assets']
    curr_liabs = df_hist.loc[last_idx, 'Liabilities']
    
    for idx, (dt, pred) in enumerate(zip(future_dates, future_predictions)):
        if curr_assets > 0:
            liab_ratio = curr_liabs / curr_assets
            est_assets = pred / (1 - liab_ratio) if liab_ratio < 1 else pred + curr_liabs
            est_liabs = est_assets - pred
        else:
            est_assets = max(0.0, pred)
            est_liabs = est_assets - pred
            
        future_records.append({
            'Date': dt,
            'Net Worth': pred,
            'Assets': est_assets,
            'Liabilities': est_liabs,
            'Type': 'Forecasted'
        })
        
    df_forecast = pd.DataFrame(future_records)
    combined_df = pd.concat([df_hist[['Date', 'Net Worth', 'Assets', 'Liabilities', 'Type']], df_forecast], ignore_index=True)
    
    return {
        'data': combined_df,
        'slope': slope,
        'forecast_12m': float(future_predictions[-1])
    }
