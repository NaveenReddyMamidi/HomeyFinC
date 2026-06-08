import pandas as pd
import numpy as np
from sklearn.linear_model import LinearRegression
from datetime import datetime, timedelta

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
