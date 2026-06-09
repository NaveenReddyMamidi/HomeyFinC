import random
from datetime import date, timedelta
import db_manager

def populate_user_sample_data(user_id):
    """Seeds realistic financial history for a specific user ID without altering other data."""
    today = date.today()
    
    # Categories
    expense_categories = ["Rent/Utilities", "Food", "Shopping", "Entertainment", "Travel", "Healthcare", "Miscellaneous"]
    savings_categories = ["Savings Account", "Mutual Funds", "Stocks", "Retirement", "Crypto", "Provident Fund (PF)"]

    # 1. Populate Savings Goals
    db_manager.add_savings_goal(user_id, "Emergency Fund", 150000.00, today + timedelta(days=365), 50000.00)
    db_manager.add_savings_goal(user_id, "European Vacation", 60000.00, today + timedelta(days=180), 15000.00)
    db_manager.add_savings_goal(user_id, "New Laptop", 20000.00, today + timedelta(days=60), 12000.00)

    # 2. Populate Expenses & Savings historically (past 90 days)
    start_date = today - timedelta(days=90)
    
    for i in range(91):
        current_date = start_date + timedelta(days=i)
        
        # Monthly Rent on the 1st
        if current_date.day == 1:
            db_manager.add_expense(user_id, current_date, 15000.00, "Rent/Utilities", "Monthly Rent")
            
        # Monthly Utilities on the 5th
        if current_date.day == 5:
            db_manager.add_expense(user_id, current_date, 2200.00, "Rent/Utilities", "Electricity & Water Bill")
            db_manager.add_expense(user_id, current_date, 999.00, "Rent/Utilities", "High-speed Internet")

        # Weekly Savings Deposit on Sundays (including PF and Stocks)
        if current_date.weekday() == 6:  # Sunday
            save_amt = random.choice([1500.00, 2000.00, 2500.00, 3000.00])
            save_cat = random.choice(savings_categories)
            db_manager.add_saving(user_id, current_date, save_amt, save_cat, f"Weekly deposit to {save_cat}")

        # Daily Food expense
        food_amt = round(random.uniform(150.00, 450.00), 2)
        db_manager.add_expense(user_id, current_date, food_amt, "Food", "Groceries / Dining")

        # Occasional Shopping (every 4-5 days)
        if random.random() < 0.2:
            shop_amt = round(random.uniform(200.00, 1500.00), 2)
            db_manager.add_expense(user_id, current_date, shop_amt, "Shopping", "Clothing / Gadgets")

        # Occasional Entertainment on Friday/Saturday
        if current_date.weekday() in [4, 5] and random.random() < 0.7:
            ent_amt = round(random.uniform(300.00, 1000.00), 2)
            # Add an anomaly: an abnormally high entertainment expense on a specific day
            if i == 45: # middle of timeline
                ent_amt = 4500.00
                desc = "VIP Concert Tickets (Special Event)"
            else:
                desc = "Movie / Restaurant with friends"
            db_manager.add_expense(user_id, current_date, ent_amt, "Entertainment", desc)

        # Occasional Travel / Fuel (every 3 days)
        if i % 3 == 0:
            travel_amt = round(random.uniform(250.00, 600.00), 2)
            db_manager.add_expense(user_id, current_date, travel_amt, "Travel", "Fuel / Uber")

        # Occasional Healthcare
        if random.random() < 0.05:
            health_amt = round(random.uniform(150.00, 800.00), 2)
            db_manager.add_expense(user_id, current_date, health_amt, "Healthcare", "Pharmacy / Doctor consultation")

        # Miscellaneous
        if random.random() < 0.1:
            misc_amt = round(random.uniform(50.00, 350.00), 2)
            db_manager.add_expense(user_id, current_date, misc_amt, "Miscellaneous", "Coffee / Small buys")

    # 3. Populate Bills
    # Overdue bill
    db_manager.add_bill(user_id, "Water Bill", 450.00, today - timedelta(days=2), "Rent/Utilities", "Pending")
    # Upcoming bill (due in 2 days)
    db_manager.add_bill(user_id, "Electricity Bill", 1200.00, today + timedelta(days=2), "Rent/Utilities", "Pending")
    # Upcoming bill (due in 5 days)
    db_manager.add_bill(user_id, "Netflix Premium", 649.00, today + timedelta(days=5), "Entertainment", "Pending")
    # Paid bills
    db_manager.add_bill(user_id, "Gym Membership", 500.00, today - timedelta(days=10), "Healthcare", "Paid")
    db_manager.add_bill(user_id, "Gas Bill", 350.00, today - timedelta(days=15), "Rent/Utilities", "Paid")

    # 4. Populate Loans and Credit Cards
    db_manager.add_loan(
        user_id, 
        "HDFC Home Loan", 
        5000000.00,  # Principal Amount
        8.45,        # Interest Rate %
        38400.00,    # EMI Amount
        4250000.00,  # Outstanding Loan Left
        18.5,        # Years Left
        today - timedelta(days=500)
    )
    
    db_manager.add_credit_card(
        user_id,
        "HDFC Regalia CC",
        300000.00,   # Limit
        25600.00,    # Outstanding Balance
        today + timedelta(days=12)
    )
    db_manager.add_credit_card(
        user_id,
        "SBI SimplyClick CC",
        150000.00,
        12450.00,
        today + timedelta(days=18)
    )

    # 5. Populate Insurance Policies
    db_manager.add_insurance(
        user_id,
        "LIC Tech Term Life Plan",
        "Life",
        "POL-887163-LT",
        10000000.00, # Sum Assured (1 Crore)
        12500.00,    # Annual Premium
        "Annually",
        today + timedelta(days=45)
    )
    db_manager.add_insurance(
        user_id,
        "Niva Bupa Health ReAssure",
        "Health",
        "POL-441092-HE",
        1000000.00,  # 10 Lakhs Coverage
        1850.00,     # Monthly Premium
        "Monthly",
        today + timedelta(days=5)
    )
    db_manager.add_insurance(
        user_id,
        "ICICI Lombard Car Policy",
        "Vehicle",
        "POL-550187-VE",
        650000.00,   # Insured Declared Value
        7200.00,     # Annual Premium
        "Annually",
        today - timedelta(days=10) # Due in past (warning state)
    )

    # 6. Populate Sukanya Samriddhi Yojana (SSY) Accounts
    db_manager.add_ssy_account(
        user_id,
        "Aaradhya Reddy",
        today - timedelta(days=365*8), # DOB (8 years old)
        today - timedelta(days=365*4), # Opening Date (4 years ago)
        125000.00                      # Current Balance
    )

    # 7. Populate PPF Accounts
    db_manager.add_ppf_account(
        user_id,
        "SBI PPF Account",
        today - timedelta(days=365*3), # Opened 3 years ago
        150000.00                      # Current Balance
    )

    # 8. Populate Fixed & Recurring Deposits
    db_manager.add_fixed_deposit(
        user_id,
        "HDFC Bank FD",
        "FD",
        200000.00,                      # Principal
        7.10,                           # Interest Rate %
        24,                             # Tenure in months (2 years)
        today - timedelta(days=180)     # Opened 6 months ago
    )
    db_manager.add_fixed_deposit(
        user_id,
        "ICICI Bank RD",
        "RD",
        5000.00,                        # Monthly deposit
        6.75,                           # Interest Rate %
        12,                             # Tenure in months (1 year)
        today - timedelta(days=90),     # Opened 3 months ago
        15000.00                        # Current Balance (3 deposits)
    )

    # 9. Populate Monthly Spending Budgets
    db_manager.set_monthly_budget(user_id, "Food", 15000.00)
    db_manager.set_monthly_budget(user_id, "Rent/Utilities", 25000.00)
    db_manager.set_monthly_budget(user_id, "Shopping", 8000.00)
    db_manager.set_monthly_budget(user_id, "Entertainment", 6000.00)
    db_manager.set_monthly_budget(user_id, "Travel", 5000.00)
    db_manager.set_monthly_budget(user_id, "Miscellaneous", 3000.00)

    # 10. Populate Home Assets
    db_manager.add_home_asset(
        user_id,
        "Hyundai Creta 1.5",
        "Vehicle",
        today - timedelta(days=365*2), # purchased 2 years ago
        1400000.00,                     # purchase price (14 Lakhs)
        10.00,                          # 10% annual depreciation
        False,
        None
    )
    db_manager.add_home_asset(
        user_id,
        "24k Gold Jewelry (50g)",
        "Gold/Jewelry",
        today - timedelta(days=365*5), # purchased 5 years ago
        225000.00,                      # purchase price
        5.50,                           # 5.5% annual appreciation
        True,
        None
    )
    db_manager.add_home_asset(
        user_id,
        "LG OLED 55 Smart TV",
        "Electronics",
        today - timedelta(days=180),   # purchased 6 months ago
        120000.00,                      # 1.2 Lakhs
        15.00,                          # 15% annual depreciation
        False,
        None
    )
    db_manager.add_home_asset(
        user_id,
        "3BHK Apartment in Gachibowli",
        "Real Estate",
        today - timedelta(days=365*3), # purchased 3 years ago
        8500000.00,                     # purchase price (85 Lakhs)
        6.00,                           # 6% annual appreciation
        True,
        None
    )



def populate_sample_data():
    """Populates the database with default users and seeds naveen's account with 90 days of history."""
    # 1. Drop existing tables if they exist to force clean schema recreation
    try:
        with db_manager.get_connection() as conn:
            conn.autocommit = True
            with conn.cursor() as cur:
                cur.execute("""
                    DROP TABLE IF EXISTS notification_logs CASCADE;
                    DROP TABLE IF EXISTS bills CASCADE;
                    DROP TABLE IF EXISTS savings_goals CASCADE;
                    DROP TABLE IF EXISTS savings CASCADE;
                    DROP TABLE IF EXISTS expenses CASCADE;
                    DROP TABLE IF EXISTS loans CASCADE;
                    DROP TABLE IF EXISTS credit_cards CASCADE;
                    DROP TABLE IF EXISTS insurances CASCADE;
                    DROP TABLE IF EXISTS ssy_accounts CASCADE;
                    DROP TABLE IF EXISTS ppf_accounts CASCADE;
                    DROP TABLE IF EXISTS fixed_deposits CASCADE;
                    DROP TABLE IF EXISTS monthly_budgets CASCADE;
                    DROP TABLE IF EXISTS home_assets CASCADE;
                    DROP TABLE IF EXISTS user_settings CASCADE;
                    DROP TABLE IF EXISTS users CASCADE;
                """)
        print("Database tables dropped. Recreating fresh schema...")
    except Exception as e:
        print(f"Warning/Info: could not drop tables (they might not exist yet): {e}")

    # 2. Ensure database is initialized with fresh tables
    db_manager.init_db()

    print("Database schema created. Seeding users...")

    # 3. Register default accounts
    # Password: password123
    user_naveen_id = db_manager.register_user("naveen", "password123")
    user_demo_id = db_manager.register_user("demo", "password123")
    
    print(f"Users created! naveen (ID: {user_naveen_id}), demo (ID: {user_demo_id})")

    # Seed naveen's account
    populate_user_sample_data(user_naveen_id)

    # 5. Populate some demo savings goals for the demo account
    today = date.today()
    db_manager.add_savings_goal(user_demo_id, "Emergency Fund", 50000.00, today + timedelta(days=365), 500.00)
    db_manager.add_credit_card(user_demo_id, "SBI SimplyClick CC", 100000.00, 0.00, today + timedelta(days=20))

    print("Sample data populated successfully!")

if __name__ == "__main__":
    populate_sample_data()
