import os
import psycopg2
from psycopg2.extras import RealDictCursor
import hashlib
import secrets
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", "5432")
DB_USER = os.getenv("DB_USER", "postgres")
DB_PASSWORD = os.getenv("DB_PASSWORD", "postgres")
DB_NAME = os.getenv("DB_NAME", "home_finance")

from contextlib import contextmanager
from psycopg2.pool import ThreadedConnectionPool

_pool = None

def get_pool_connection(dbname=None):
    global _pool
    db = dbname if dbname else DB_NAME
    if db == DB_NAME:
        if _pool is None:
            _pool = ThreadedConnectionPool(
                1, 20,
                host=DB_HOST,
                port=DB_PORT,
                user=DB_USER,
                password=DB_PASSWORD,
                dbname=DB_NAME
            )
        return _pool.getconn()
    else:
        return psycopg2.connect(
            host=DB_HOST,
            port=DB_PORT,
            user=DB_USER,
            password=DB_PASSWORD,
            dbname=db
        )

def clear_ml_cache():
    try:
        import streamlit as st
        st.cache_data.clear()
    except Exception:
        pass

class ConnectionContext:
    def __init__(self, dbname=None):
        self.dbname = dbname if dbname else DB_NAME
        self.raw_conn = get_pool_connection(self.dbname)
        self.conn = MutationTrackingConnection(self.raw_conn)

    def __enter__(self):
        return self.conn

    def __exit__(self, exc_type, exc_val, exc_tb):
        try:
            if exc_type is not None:
                if not self.raw_conn.autocommit:
                    self.raw_conn.rollback()
            else:
                if not self.raw_conn.autocommit:
                    self.raw_conn.commit()
            if self.conn.mutated:
                clear_ml_cache()
        finally:
            if self.dbname == DB_NAME and _pool is not None:
                _pool.putconn(self.raw_conn)
            else:
                self.raw_conn.close()

    def __getattr__(self, name):
        return getattr(self.conn, name)

    def __setattr__(self, name, value):
        if name in ('dbname', 'raw_conn', 'conn'):
            super().__setattr__(name, value)
        else:
            setattr(self.conn, name, value)

    def close(self):
        if self.dbname == DB_NAME and _pool is not None:
            _pool.putconn(self.raw_conn)
        else:
            self.raw_conn.close()

class MutationTrackingConnection:
    def __init__(self, conn):
        self._conn = conn
        self.mutated = False

    def cursor(self, *args, **kwargs):
        cur = self._conn.cursor(*args, **kwargs)
        return MutationTrackingCursor(cur, self)

    def __getattr__(self, name):
        return getattr(self._conn, name)

    def __setattr__(self, name, value):
        if name in ('_conn', 'mutated'):
            super().__setattr__(name, value)
        else:
            setattr(self._conn, name, value)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        return self._conn.__exit__(exc_type, exc_val, exc_tb)

class MutationTrackingCursor:
    def __init__(self, cursor, conn_proxy):
        self._cur = cursor
        self._conn_proxy = conn_proxy

    def _check_mutation(self, query):
        try:
            import re
            if isinstance(query, bytes):
                query_str = query.decode('utf-8', errors='ignore')
            else:
                query_str = str(query)
            clean_q = re.sub(r'/\*.*?\*/', '', query_str, flags=re.DOTALL)
            clean_q = re.sub(r'--.*?\n', '\n', clean_q)
            clean_q = clean_q.strip().upper()
            if any(clean_q.startswith(kw) for kw in ["INSERT", "UPDATE", "DELETE", "DROP", "ALTER", "CREATE"]):
                self._conn_proxy.mutated = True
        except Exception:
            pass

    def execute(self, query, vars=None):
        self._check_mutation(query)
        return self._cur.execute(query, vars)

    def executemany(self, query, vars_list):
        self._check_mutation(query)
        return self._cur.executemany(query, vars_list)

    def __getattr__(self, name):
        return getattr(self._cur, name)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        return self._cur.__exit__(exc_type, exc_val, exc_tb)

def get_connection(dbname=None):
    return ConnectionContext(dbname)

# --- SECURITY HELPERS ---

def hash_password(password, salt=None):
    """Securely hash a password using standard PBKDF2 with SHA-256 and salt."""
    if not salt:
        salt = secrets.token_hex(16)
    pwd_hash = hashlib.pbkdf2_hmac(
        'sha256', 
        password.encode('utf-8'), 
        salt.encode('utf-8'), 
        100000
    ).hex()
    return f"{pwd_hash}:{salt}"

def verify_password(stored_password, provided_password):
    """Verify a password match against stored hash/salt string."""
    try:
        pwd_hash, salt = stored_password.split(':')
        comp_hash = hashlib.pbkdf2_hmac(
            'sha256', 
            provided_password.encode('utf-8'), 
            salt.encode('utf-8'), 
            100000
        ).hex()
        return pwd_hash == comp_hash
    except Exception:
        return False

# --- DATABASE SETUP ---

def init_db():
    """Check if database exists; create it and schema tables with relational integrity."""
    # 1. Connect to default 'postgres' database to check/create the target database
    conn = None
    try:
        conn = psycopg2.connect(
            host=DB_HOST,
            port=DB_PORT,
            user=DB_USER,
            password=DB_PASSWORD,
            dbname="postgres"
        )
        conn.autocommit = True
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_catalog.pg_database WHERE datname = %s", (DB_NAME,))
            exists = cur.fetchone()
            if not exists:
                cur.execute(f'CREATE DATABASE "{DB_NAME}"')
                print(f"Database '{DB_NAME}' created successfully.")
    except Exception as e:
        print(f"Info/Warning: Error checking/creating database '{DB_NAME}': {e}")
    finally:
        if conn:
            conn.close()

    # 2. Connect to the target database and create tables
    try:
        conn = get_connection()
        conn.autocommit = True
        with conn.cursor() as cur:
            # Users Table
            cur.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id SERIAL PRIMARY KEY,
                    username VARCHAR(50) UNIQUE NOT NULL,
                    password_hash VARCHAR(255) NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)

            # User Settings Table (Isolates SMTP & Twilio settings per user)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS user_settings (
                    user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
                    smtp_email VARCHAR(100),
                    smtp_password TEXT,
                    receiver_email VARCHAR(100),
                    twilio_account_sid VARCHAR(100),
                    twilio_auth_token TEXT,
                    twilio_phone_number VARCHAR(20),
                    receiver_mobile VARCHAR(20),
                    days_alert INTEGER DEFAULT 3,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)

            # Expenses Table with user relation
            cur.execute("""
                CREATE TABLE IF NOT EXISTS expenses (
                    id SERIAL PRIMARY KEY,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    expense_date DATE NOT NULL,
                    amount NUMERIC(12, 2) NOT NULL,
                    category VARCHAR(50) NOT NULL,
                    description TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)

            # Savings Table with user relation
            cur.execute("""
                CREATE TABLE IF NOT EXISTS savings (
                    id SERIAL PRIMARY KEY,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    savings_date DATE NOT NULL,
                    amount NUMERIC(12, 2) NOT NULL,
                    category VARCHAR(50) NOT NULL,
                    description TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)

            # Savings Goals Table with user relation
            cur.execute("""
                CREATE TABLE IF NOT EXISTS savings_goals (
                    id SERIAL PRIMARY KEY,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    goal_name VARCHAR(100) NOT NULL,
                    target_amount NUMERIC(12, 2) NOT NULL,
                    target_date DATE NOT NULL,
                    current_amount NUMERIC(12, 2) DEFAULT 0.00,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)

            # Bills Table with user relation
            cur.execute("""
                CREATE TABLE IF NOT EXISTS bills (
                    id SERIAL PRIMARY KEY,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    bill_name VARCHAR(100) NOT NULL,
                    amount NUMERIC(12, 2) NOT NULL,
                    due_date DATE NOT NULL,
                    category VARCHAR(50) NOT NULL,
                    status VARCHAR(20) DEFAULT 'Pending',
                    email_sent BOOLEAN DEFAULT FALSE,
                    sms_sent BOOLEAN DEFAULT FALSE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)

            # Notification Logs Table
            cur.execute("""
                CREATE TABLE IF NOT EXISTS notification_logs (
                    id SERIAL PRIMARY KEY,
                    sent_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    bill_id INTEGER NOT NULL REFERENCES bills(id) ON DELETE CASCADE,
                    notification_type VARCHAR(10) NOT NULL,
                    status VARCHAR(20) NOT NULL,
                    error_message TEXT
                );
            """)

            # Loans Table with user relation
            cur.execute("""
                CREATE TABLE IF NOT EXISTS loans (
                    id SERIAL PRIMARY KEY,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    loan_name VARCHAR(100) NOT NULL,
                    principal_amount NUMERIC(12, 2) NOT NULL,
                    interest_rate NUMERIC(5, 2) NOT NULL,
                    monthly_emi NUMERIC(12, 2) NOT NULL,
                    outstanding_amount NUMERIC(12, 2) NOT NULL,
                    years_left NUMERIC(5, 2) NOT NULL,
                    start_date DATE NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)

            # Credit Cards Table with user relation
            cur.execute("""
                CREATE TABLE IF NOT EXISTS credit_cards (
                    id SERIAL PRIMARY KEY,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    card_name VARCHAR(100) NOT NULL,
                    credit_limit NUMERIC(12, 2) NOT NULL,
                    outstanding_balance NUMERIC(12, 2) DEFAULT 0.00,
                    due_date DATE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)

            # Insurances Table with user relation
            cur.execute("""
                CREATE TABLE IF NOT EXISTS insurances (
                    id SERIAL PRIMARY KEY,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    policy_name VARCHAR(100) NOT NULL,
                    insurance_type VARCHAR(50) NOT NULL,
                    policy_number VARCHAR(50),
                    coverage_amount NUMERIC(12, 2) NOT NULL,
                    premium_amount NUMERIC(12, 2) NOT NULL,
                    premium_frequency VARCHAR(20) NOT NULL,
                    next_due_date DATE NOT NULL,
                    status VARCHAR(20) DEFAULT 'Active',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)

            # Sukanya Samriddhi Yojana (SSY) accounts table
            cur.execute("""
                CREATE TABLE IF NOT EXISTS ssy_accounts (
                    id SERIAL PRIMARY KEY,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    child_name VARCHAR(100) NOT NULL,
                    child_dob DATE NOT NULL,
                    opening_date DATE NOT NULL,
                    current_balance NUMERIC(12, 2) DEFAULT 0.00,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)

            # PPF accounts table
            cur.execute("""
                CREATE TABLE IF NOT EXISTS ppf_accounts (
                    id SERIAL PRIMARY KEY,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    account_name VARCHAR(100) NOT NULL,
                    opening_date DATE NOT NULL,
                    current_balance NUMERIC(12, 2) DEFAULT 0.00,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)

            # Fixed / Recurring Deposits table
            cur.execute("""
                CREATE TABLE IF NOT EXISTS fixed_deposits (
                    id SERIAL PRIMARY KEY,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    bank_name VARCHAR(100) NOT NULL,
                    deposit_type VARCHAR(20) NOT NULL,
                    principal_amount NUMERIC(12, 2) NOT NULL,
                    interest_rate NUMERIC(5, 2) NOT NULL,
                    tenure_months INTEGER NOT NULL,
                    opening_date DATE NOT NULL,
                    current_balance NUMERIC(12, 2) NOT NULL,
                    status VARCHAR(20) DEFAULT 'Active',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)

            # Monthly Spending Budgets table
            cur.execute("""
                CREATE TABLE IF NOT EXISTS monthly_budgets (
                    id SERIAL PRIMARY KEY,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    category VARCHAR(50) NOT NULL,
                    monthly_limit NUMERIC(12, 2) NOT NULL,
                    UNIQUE(user_id, category)
                );
            """)

            # Home Assets table
            cur.execute("""
                CREATE TABLE IF NOT EXISTS home_assets (
                    id SERIAL PRIMARY KEY,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    asset_name VARCHAR(100) NOT NULL,
                    category VARCHAR(50) NOT NULL,
                    purchase_date DATE NOT NULL,
                    purchase_price NUMERIC(12, 2) NOT NULL,
                    depreciation_rate NUMERIC(5, 2) DEFAULT 0.00,
                    is_appreciating BOOLEAN DEFAULT FALSE,
                    market_value_override NUMERIC(12, 2) DEFAULT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)

            # Income Table
            cur.execute("""
                CREATE TABLE IF NOT EXISTS income (
                    id SERIAL PRIMARY KEY,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    income_date DATE NOT NULL,
                    amount NUMERIC(12, 2) NOT NULL,
                    source VARCHAR(50) NOT NULL,
                    description TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)

            # Family Links Table
            cur.execute("""
                CREATE TABLE IF NOT EXISTS family_links (
                    id SERIAL PRIMARY KEY,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    member_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    status VARCHAR(20) DEFAULT 'Pending',
                    UNIQUE(user_id, member_id)
                );
            """)

            # Expense Splits Table
            cur.execute("""
                CREATE TABLE IF NOT EXISTS expense_splits (
                    id SERIAL PRIMARY KEY,
                    expense_id INTEGER NOT NULL REFERENCES expenses(id) ON DELETE CASCADE,
                    payer_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    debtor_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    amount NUMERIC(12, 2) NOT NULL,
                    status VARCHAR(20) DEFAULT 'Unpaid'
                );
            """)

            # Upgrade migrations for existing tables
            cur.execute("ALTER TABLE home_assets ADD COLUMN IF NOT EXISTS is_appreciating BOOLEAN DEFAULT FALSE;")
            cur.execute("ALTER TABLE home_assets ADD COLUMN IF NOT EXISTS market_value_override NUMERIC(12, 2) DEFAULT NULL;")

        print("Database schema verified/created successfully.")
    except Exception as e:
        print(f"Error setting up tables: {e}")
        raise e
    finally:
        if conn:
            conn.close()

# --- USERS & AUTH CRUD ---

def register_user(username, password):
    """Hash password and register a new user. Automatically inserts blank settings."""
    username_clean = username.strip().lower()
    hashed = hash_password(password)
    
    with get_connection() as conn:
        conn.autocommit = False
        try:
            with conn.cursor() as cur:
                # 1. Insert user
                cur.execute("""
                    INSERT INTO users (username, password_hash)
                    VALUES (%s, %s)
                    RETURNING id;
                """, (username_clean, hashed))
                user_id = cur.fetchone()[0]
                
                # 2. Insert blank default user settings
                cur.execute("""
                    INSERT INTO user_settings (user_id)
                    VALUES (%s);
                """, (user_id,))
                
            conn.commit()
            return user_id
        except Exception as e:
            conn.rollback()
            raise e

def login_user(username, password):
    """Authenticate username and password. Returns user dictionary if successful, else None."""
    username_clean = username.strip().lower()
    with get_connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("SELECT * FROM users WHERE username = %s", (username_clean,))
            user = cur.fetchone()
            if user and verify_password(user['password_hash'], password):
                return {
                    "id": user['id'],
                    "username": user['username']
                }
    return None

def check_username_exists(username):
    """Checks if a username has already been registered."""
    username_clean = username.strip().lower()
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM users WHERE username = %s", (username_clean,))
            return cur.fetchone() is not None

# --- USER SETTINGS CRUD ---

def get_user_settings(user_id):
    """Retrieve integration settings for a user."""
    with get_connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("SELECT * FROM user_settings WHERE user_id = %s", (user_id,))
            return cur.fetchone()

def save_user_settings(user_id, settings_dict):
    """Updates user settings fields."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                UPDATE user_settings 
                SET smtp_email = %s,
                    smtp_password = %s,
                    receiver_email = %s,
                    twilio_account_sid = %s,
                    twilio_auth_token = %s,
                    twilio_phone_number = %s,
                    receiver_mobile = %s,
                    days_alert = %s
                WHERE user_id = %s;
            """, (
                settings_dict.get('smtp_email'),
                settings_dict.get('smtp_password'),
                settings_dict.get('receiver_email'),
                settings_dict.get('twilio_account_sid'),
                settings_dict.get('twilio_auth_token'),
                settings_dict.get('twilio_phone_number'),
                settings_dict.get('receiver_mobile'),
                settings_dict.get('days_alert', 3),
                user_id
            ))

# --- DYNAMIC CATEGORIES HELPERS ---

def get_user_expense_categories(user_id):
    """Fetch distinct custom categories a user has created in their expenses."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT DISTINCT category FROM expenses WHERE user_id = %s ORDER BY category", (user_id,))
            return [row[0] for row in cur.fetchall()]

def get_user_savings_categories(user_id):
    """Fetch distinct custom categories a user has created in their savings."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT DISTINCT category FROM savings WHERE user_id = %s ORDER BY category", (user_id,))
            return [row[0] for row in cur.fetchall()]

def get_user_bill_categories(user_id):
    """Fetch distinct custom categories a user has created in their bills."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT DISTINCT category FROM bills WHERE user_id = %s ORDER BY category", (user_id,))
            return [row[0] for row in cur.fetchall()]

# --- EXPENSES CRUD ---

def add_expense(user_id, expense_date, amount, category, description):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO expenses (user_id, expense_date, amount, category, description)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING id;
            """, (user_id, expense_date, amount, category, description))
            return cur.fetchone()[0]

def get_expenses(user_id, start_date=None, end_date=None, category=None):
    with get_connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            query = "SELECT * FROM expenses WHERE user_id = %s"
            params = [user_id]
            if start_date:
                query += " AND expense_date >= %s"
                params.append(start_date)
            if end_date:
                query += " AND expense_date <= %s"
                params.append(end_date)
            if category:
                query += " AND category = %s"
                params.append(category)
            query += " ORDER BY expense_date DESC, id DESC"
            cur.execute(query, params)
            return cur.fetchall()

def delete_expense(user_id, expense_id):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM expenses WHERE user_id = %s AND id = %s", (user_id, expense_id))

# --- SAVINGS CRUD ---

def add_saving(user_id, savings_date, amount, category, description):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO savings (user_id, savings_date, amount, category, description)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING id;
            """, (user_id, savings_date, amount, category, description))
            return cur.fetchone()[0]

def get_savings(user_id, start_date=None, end_date=None):
    with get_connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            query = "SELECT * FROM savings WHERE user_id = %s"
            params = [user_id]
            if start_date:
                query += " AND savings_date >= %s"
                params.append(start_date)
            if end_date:
                query += " AND savings_date <= %s"
                params.append(end_date)
            query += " ORDER BY savings_date DESC, id DESC"
            cur.execute(query, params)
            return cur.fetchall()

def delete_saving(user_id, saving_id):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM savings WHERE user_id = %s AND id = %s", (user_id, saving_id))

# --- SAVINGS GOALS CRUD ---

def add_savings_goal(user_id, goal_name, target_amount, target_date, current_amount=0.00):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO savings_goals (user_id, goal_name, target_amount, target_date, current_amount)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING id;
            """, (user_id, goal_name, target_amount, target_date, current_amount))
            return cur.fetchone()[0]

def get_savings_goals(user_id):
    with get_connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("SELECT * FROM savings_goals WHERE user_id = %s ORDER BY target_date ASC", (user_id,))
            return cur.fetchall()

def update_savings_goal_progress(user_id, goal_id, current_amount):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                UPDATE savings_goals 
                SET current_amount = %s 
                WHERE user_id = %s AND id = %s;
            """, (current_amount, user_id, goal_id))

def delete_savings_goal(user_id, goal_id):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM savings_goals WHERE user_id = %s AND id = %s", (user_id, goal_id))

# --- BILLS CRUD ---

def add_bill(user_id, bill_name, amount, due_date, category, status='Pending'):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO bills (user_id, bill_name, amount, due_date, category, status)
                VALUES (%s, %s, %s, %s, %s, %s)
                RETURNING id;
            """, (user_id, bill_name, amount, due_date, category, status))
            return cur.fetchone()[0]

def get_bills(user_id, status=None):
    with get_connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            query = "SELECT * FROM bills WHERE user_id = %s"
            params = [user_id]
            if status:
                query += " AND status = %s"
                params.append(status)
            query += " ORDER BY due_date ASC, id DESC"
            cur.execute(query, params)
            return cur.fetchall()

def get_all_pending_bills_with_settings():
    """Fetches all pending bills across all users coupled with their settings for background service."""
    with get_connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("""
                SELECT b.*, 
                       us.smtp_email, us.smtp_password, us.receiver_email,
                       us.twilio_account_sid, us.twilio_auth_token, us.twilio_phone_number, us.receiver_mobile,
                       us.days_alert
                FROM bills b
                JOIN user_settings us ON b.user_id = us.user_id
                WHERE b.status = 'Pending'
                ORDER BY b.due_date ASC;
            """)
            return cur.fetchall()

def update_bill_status(user_id, bill_id, status):
    with get_connection() as conn:
        with conn.cursor() as cur:
            if status == 'Paid':
                cur.execute("""
                    UPDATE bills 
                    SET status = %s, email_sent = TRUE, sms_sent = TRUE 
                    WHERE user_id = %s AND id = %s;
                """, (status, user_id, bill_id))
            else:
                cur.execute("""
                    UPDATE bills 
                    SET status = %s, email_sent = FALSE, sms_sent = FALSE 
                    WHERE user_id = %s AND id = %s;
                """, (status, user_id, bill_id))

def update_bill_notification_status(bill_id, email_sent=None, sms_sent=None):
    with get_connection() as conn:
        with conn.cursor() as cur:
            if email_sent is not None:
                cur.execute("UPDATE bills SET email_sent = %s WHERE id = %s", (email_sent, bill_id))
            if sms_sent is not None:
                cur.execute("UPDATE bills SET sms_sent = %s WHERE id = %s", (sms_sent, bill_id))

def delete_bill(user_id, bill_id):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM bills WHERE user_id = %s AND id = %s", (user_id, bill_id))

# --- NOTIFICATION LOGS CRUD ---

def log_notification(bill_id, notification_type, status, error_message=None):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO notification_logs (bill_id, notification_type, status, error_message)
                VALUES (%s, %s, %s, %s)
                RETURNING id;
            """, (bill_id, notification_type, status, error_message))
            return cur.fetchone()[0]

def get_notification_logs(user_id, limit=50):
    with get_connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("""
                SELECT nl.*, b.bill_name, b.amount, b.due_date 
                FROM notification_logs nl
                JOIN bills b ON nl.bill_id = b.id
                WHERE b.user_id = %s
                ORDER BY nl.sent_at DESC 
                LIMIT %s
            """, (user_id, limit))
            return cur.fetchall()

# --- LOANS CRUD ---

def add_loan(user_id, loan_name, principal_amount, interest_rate, monthly_emi, outstanding_amount, years_left, start_date):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO loans (user_id, loan_name, principal_amount, interest_rate, monthly_emi, outstanding_amount, years_left, start_date)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id;
            """, (user_id, loan_name, principal_amount, interest_rate, monthly_emi, outstanding_amount, years_left, start_date))
            return cur.fetchone()[0]

def get_loans(user_id):
    with get_connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("SELECT * FROM loans WHERE user_id = %s ORDER BY start_date DESC", (user_id,))
            return cur.fetchall()

def record_emi_payment(user_id, loan_id, emi_amount, payment_date):
    """Deducts EMI amount from outstanding loan, adjusts years remaining, and records matching expense."""
    with get_connection() as conn:
        conn.autocommit = False
        try:
            with conn.cursor() as cur:
                # 1. Fetch loan details
                cur.execute("SELECT loan_name, outstanding_amount, years_left FROM loans WHERE user_id = %s AND id = %s", (user_id, loan_id))
                loan = cur.fetchone()
                if not loan:
                    raise Exception("Loan record not found.")
                
                loan_name, outstanding, years = loan[0], float(loan[1]), float(loan[2])
                
                # 2. Compute new outstanding and tenure reduction
                new_outstanding = max(0.00, outstanding - float(emi_amount))
                # Reduce remaining years by 1 month (1/12 ≈ 0.08 years)
                new_years = max(0.00, years - (1.0 / 12.0))
                
                # 3. Update loan record
                cur.execute("""
                    UPDATE loans 
                    SET outstanding_amount = %s, years_left = %s 
                    WHERE user_id = %s AND id = %s;
                """, (new_outstanding, new_years, user_id, loan_id))
                
                # 4. Insert corresponding expense log
                cur.execute("""
                    INSERT INTO expenses (user_id, expense_date, amount, category, description)
                    VALUES (%s, %s, %s, 'Rent/Utilities', %s);
                """, (user_id, payment_date, emi_amount, f"EMI Payment: {loan_name}"))
                
            conn.commit()
            return True
        except Exception as e:
            conn.rollback()
            raise e

def delete_loan(user_id, loan_id):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM loans WHERE user_id = %s AND id = %s", (user_id, loan_id))

# --- CREDIT CARDS CRUD ---

def add_credit_card(user_id, card_name, credit_limit, outstanding_balance, due_date):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO credit_cards (user_id, card_name, credit_limit, outstanding_balance, due_date)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING id;
            """, (user_id, card_name, credit_limit, outstanding_balance, due_date))
            return cur.fetchone()[0]

def get_credit_cards(user_id):
    with get_connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("SELECT * FROM credit_cards WHERE user_id = %s ORDER BY card_name ASC", (user_id,))
            return cur.fetchall()

def record_card_payment(user_id, card_id, payment_amount, payment_date):
    """Deducts card outstanding balance and logs matching expense."""
    with get_connection() as conn:
        conn.autocommit = False
        try:
            with conn.cursor() as cur:
                # 1. Fetch card details
                cur.execute("SELECT card_name, outstanding_balance FROM credit_cards WHERE user_id = %s AND id = %s", (user_id, card_id))
                card = cur.fetchone()
                if not card:
                    raise Exception("Credit Card record not found.")
                
                card_name, outstanding = card[0], float(card[1])
                
                # 2. Compute new outstanding
                new_outstanding = max(0.00, outstanding - float(payment_amount))
                
                # 3. Update card record
                cur.execute("""
                    UPDATE credit_cards 
                    SET outstanding_balance = %s 
                    WHERE user_id = %s AND id = %s;
                """, (new_outstanding, user_id, card_id))
                
                # 4. Insert corresponding expense log
                cur.execute("""
                    INSERT INTO expenses (user_id, expense_date, amount, category, description)
                    VALUES (%s, %s, %s, 'Credit Card Bill', %s);
                """, (user_id, payment_date, payment_amount, f"Credit Card Bill Payment: {card_name}"))
                
            conn.commit()
            return True
        except Exception as e:
            conn.rollback()
            raise e

def update_card_outstanding(user_id, card_id, new_balance):
    """Updates the credit card outstanding balance directly (e.g. statement updates)."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                UPDATE credit_cards 
                SET outstanding_balance = %s 
                WHERE user_id = %s AND id = %s;
            """, (new_balance, user_id, card_id))

def delete_credit_card(user_id, card_id):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM credit_cards WHERE user_id = %s AND id = %s", (user_id, card_id))

# --- INSURANCES CRUD ---

def add_insurance(user_id, policy_name, insurance_type, policy_number, coverage_amount, premium_amount, premium_frequency, next_due_date, status='Active'):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO insurances (user_id, policy_name, insurance_type, policy_number, coverage_amount, premium_amount, premium_frequency, next_due_date, status)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id;
            """, (user_id, policy_name, insurance_type, policy_number, coverage_amount, premium_amount, premium_frequency, next_due_date, status))
            return cur.fetchone()[0]

def get_insurances(user_id):
    with get_connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("SELECT * FROM insurances WHERE user_id = %s ORDER BY next_due_date ASC", (user_id,))
            return cur.fetchall()

def delete_insurance(user_id, insurance_id):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM insurances WHERE user_id = %s AND id = %s", (user_id, insurance_id))

def record_insurance_premium_payment(user_id, insurance_id, payment_date):
    """Deducts policy premium payment, advances next due date, and logs corresponding expense."""
    from datetime import date
    import calendar
    
    def add_months(sourcedate, months):
        month = sourcedate.month - 1 + months
        year = sourcedate.year + month // 12
        month = month % 12 + 1
        day = min(sourcedate.day, calendar.monthrange(year, month)[1])
        return date(year, month, day)

    with get_connection() as conn:
        conn.autocommit = False
        try:
            with conn.cursor() as cur:
                # 1. Fetch policy details
                cur.execute("SELECT policy_name, premium_amount, premium_frequency, next_due_date FROM insurances WHERE user_id = %s AND id = %s", (user_id, insurance_id))
                policy = cur.fetchone()
                if not policy:
                    raise Exception("Insurance policy record not found.")
                
                policy_name, premium, frequency, due_date_val = policy[0], float(policy[1]), policy[2], policy[3]
                
                # If due_date_val is a string (though it should be date), parse it
                if isinstance(due_date_val, str):
                    from datetime import datetime
                    due_date_val = datetime.strptime(due_date_val, "%Y-%m-%d").date()
                
                # 2. Shift next due date forward depending on frequency
                freq_clean = frequency.strip().capitalize()
                if freq_clean == "Monthly":
                    new_due = add_months(due_date_val, 1)
                elif freq_clean == "Quarterly":
                    new_due = add_months(due_date_val, 3)
                elif freq_clean == "Half-yearly":
                    new_due = add_months(due_date_val, 6)
                elif freq_clean == "Annually":
                    new_due = add_months(due_date_val, 12)
                else:
                    new_due = add_months(due_date_val, 1)
                    
                # 3. Update database record
                cur.execute("""
                    UPDATE insurances 
                    SET next_due_date = %s 
                    WHERE user_id = %s AND id = %s;
                """, (new_due, user_id, insurance_id))
                
                # 4. Insert corresponding expense log under 'Insurance'
                cur.execute("""
                    INSERT INTO expenses (user_id, expense_date, amount, category, description)
                    VALUES (%s, %s, %s, 'Insurance', %s);
                """, (user_id, payment_date, premium, f"Premium Payment: {policy_name}"))
                
            conn.commit()
            return new_due
        except Exception as e:
            conn.rollback()
            raise e

# --- SUKANYA SAMRIDDHI YOJANA (SSY) CRUD ---

def add_ssy_account(user_id, child_name, child_dob, opening_date, initial_balance=0.00):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO ssy_accounts (user_id, child_name, child_dob, opening_date, current_balance)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING id;
            """, (user_id, child_name, child_dob, opening_date, initial_balance))
            return cur.fetchone()[0]

def get_ssy_accounts(user_id):
    with get_connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("SELECT * FROM ssy_accounts WHERE user_id = %s ORDER BY opening_date DESC", (user_id,))
            return cur.fetchall()

def delete_ssy_account(user_id, ssy_id):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM ssy_accounts WHERE user_id = %s AND id = %s", (user_id, ssy_id))

def record_ssy_deposit(user_id, ssy_id, amount, deposit_date):
    """Logs a savings deposit to the SSY account, increments current balance, and records savings transaction."""
    with get_connection() as conn:
        conn.autocommit = False
        try:
            with conn.cursor() as cur:
                # 1. Fetch child name
                cur.execute("SELECT child_name, current_balance FROM ssy_accounts WHERE user_id = %s AND id = %s", (user_id, ssy_id))
                account = cur.fetchone()
                if not account:
                    raise Exception("SSY Account record not found.")
                
                child_name, balance = account[0], float(account[1])
                
                # 2. Compute new balance
                new_balance = balance + float(amount)
                
                # 3. Update SSY account
                cur.execute("""
                    UPDATE ssy_accounts 
                    SET current_balance = %s 
                    WHERE user_id = %s AND id = %s;
                """, (new_balance, user_id, ssy_id))
                
                # 4. Insert corresponding savings log
                cur.execute("""
                    INSERT INTO savings (user_id, savings_date, amount, category, description)
                    VALUES (%s, %s, %s, 'Sukanya Samriddhi Yojana (SSY)', %s);
                """, (user_id, deposit_date, amount, f"SSY Deposit: {child_name}"))
                
            conn.commit()
            return True
        except Exception as e:
            conn.rollback()
            raise e

# --- PPF CRUD ---

def add_ppf_account(user_id, account_name, opening_date, initial_balance=0.00):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO ppf_accounts (user_id, account_name, opening_date, current_balance)
                VALUES (%s, %s, %s, %s)
                RETURNING id;
            """, (user_id, account_name, opening_date, initial_balance))
            return cur.fetchone()[0]

def get_ppf_accounts(user_id):
    with get_connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("SELECT * FROM ppf_accounts WHERE user_id = %s ORDER BY opening_date DESC", (user_id,))
            return cur.fetchall()

def delete_ppf_account(user_id, ppf_id):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM ppf_accounts WHERE user_id = %s AND id = %s", (user_id, ppf_id))

def record_ppf_deposit(user_id, ppf_id, amount, deposit_date):
    """Logs a savings deposit to the PPF account, increments current balance, and records savings transaction."""
    with get_connection() as conn:
        conn.autocommit = False
        try:
            with conn.cursor() as cur:
                # 1. Fetch PPF details
                cur.execute("SELECT account_name, current_balance FROM ppf_accounts WHERE user_id = %s AND id = %s", (user_id, ppf_id))
                account = cur.fetchone()
                if not account:
                    raise Exception("PPF Account record not found.")
                
                account_name, balance = account[0], float(account[1])
                
                # 2. Compute new balance
                new_balance = balance + float(amount)
                
                # 3. Update PPF account
                cur.execute("""
                    UPDATE ppf_accounts 
                    SET current_balance = %s 
                    WHERE user_id = %s AND id = %s;
                """, (new_balance, user_id, ppf_id))
                
                # 4. Insert corresponding savings log
                cur.execute("""
                    INSERT INTO savings (user_id, savings_date, amount, category, description)
                    VALUES (%s, %s, %s, 'Public Provident Fund (PPF)', %s);
                """, (user_id, deposit_date, amount, f"PPF Deposit: {account_name}"))
                
            conn.commit()
            return True
        except Exception as e:
            conn.rollback()
            raise e

# --- FD / RD CRUD ---

def add_fixed_deposit(user_id, bank_name, deposit_type, principal_amount, interest_rate, tenure_months, opening_date, initial_balance=None):
    if initial_balance is None:
        initial_balance = principal_amount
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO fixed_deposits (user_id, bank_name, deposit_type, principal_amount, interest_rate, tenure_months, opening_date, current_balance)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id;
            """, (user_id, bank_name, deposit_type, principal_amount, interest_rate, tenure_months, opening_date, initial_balance))
            return cur.fetchone()[0]

def get_fixed_deposits(user_id):
    with get_connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("SELECT * FROM fixed_deposits WHERE user_id = %s ORDER BY opening_date DESC", (user_id,))
            return cur.fetchall()

def delete_fixed_deposit(user_id, fd_id):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM fixed_deposits WHERE user_id = %s AND id = %s", (user_id, fd_id))

def record_fd_rd_deposit(user_id, fd_id, amount, deposit_date):
    """Logs a savings deposit for RD, increments current balance, and records savings transaction."""
    with get_connection() as conn:
        conn.autocommit = False
        try:
            with conn.cursor() as cur:
                # 1. Fetch deposit details
                cur.execute("SELECT bank_name, current_balance, deposit_type FROM fixed_deposits WHERE user_id = %s AND id = %s", (user_id, fd_id))
                deposit = cur.fetchone()
                if not deposit:
                    raise Exception("Deposit record not found.")
                
                bank_name, balance, dep_type = deposit[0], float(deposit[1]), deposit[2]
                
                # 2. Compute new balance
                new_balance = balance + float(amount)
                
                # 3. Update deposit account
                cur.execute("""
                    UPDATE fixed_deposits 
                    SET current_balance = %s 
                    WHERE user_id = %s AND id = %s;
                """, (new_balance, user_id, fd_id))
                
                # 4. Insert corresponding savings log
                cur.execute("""
                    INSERT INTO savings (user_id, savings_date, amount, category, description)
                    VALUES (%s, %s, %s, 'Fixed/Recurring Deposit', %s);
                """, (user_id, deposit_date, amount, f"{dep_type} Deposit: {bank_name}"))
                
            conn.commit()
            return True
        except Exception as e:
            conn.rollback()
            raise e

# --- TAX DEDUCTIONS CALCULATOR ---

def get_user_tax_deductions(user_id):
    """Calculates aggregate tax-deductible savings (80C) and health insurance (80D) for the current financial year."""
    from datetime import date
    today = date.today()
    if today.month >= 4:
        fy_start = date(today.year, 4, 1)
    else:
        fy_start = date(today.year - 1, 4, 1)
        
    with get_connection() as conn:
        with conn.cursor() as cur:
            # 1. Sum up savings (80C candidates: PF, SSY, PPF)
            cur.execute("""
                SELECT category, COALESCE(SUM(amount), 0.00) 
                FROM savings 
                WHERE user_id = %s AND savings_date >= %s 
                  AND category IN ('Provident Fund (PF)', 'Sukanya Samriddhi Yojana (SSY)', 'Public Provident Fund (PPF)')
                GROUP BY category
            """, (user_id, fy_start))
            rows = cur.fetchall()
            savings_dict = {row[0]: float(row[1]) for row in rows}
            
            pf_sum = savings_dict.get('Provident Fund (PF)', 0.0)
            ssy_sum = savings_dict.get('Sukanya Samriddhi Yojana (SSY)', 0.0)
            ppf_sum = savings_dict.get('Public Provident Fund (PPF)', 0.0)
            
            # 2. Sum up life insurance premiums (80C candidate)
            cur.execute("""
                SELECT COALESCE(SUM(amount), 0.00) 
                FROM expenses 
                WHERE user_id = %s AND expense_date >= %s 
                  AND category = 'Insurance'
                  AND (description ILIKE '%%Life%%' OR description ILIKE '%%Term%%')
            """, (user_id, fy_start))
            life_ins_sum = float(cur.fetchone()[0])
            
            # 3. Sum up health insurance premiums (80D candidate)
            cur.execute("""
                SELECT COALESCE(SUM(amount), 0.00) 
                FROM expenses 
                WHERE user_id = %s AND expense_date >= %s 
                  AND category = 'Insurance'
                  AND description ILIKE '%%Health%%'
            """, (user_id, fy_start))
            health_ins_sum = float(cur.fetchone()[0])
            
            # Total 80C is capped at 1,50,000 in India
            total_80c = pf_sum + ssy_sum + ppf_sum + life_ins_sum
            
            return {
                "pf": pf_sum,
                "ssy": ssy_sum,
                "ppf": ppf_sum,
                "life_insurance": life_ins_sum,
                "total_80c_gross": total_80c,
                "total_80c_eligible": min(150000.00, total_80c),
                "health_insurance_80d": health_ins_sum,
                "health_insurance_80d_eligible": min(25000.00, health_ins_sum)
            }

# --- BUDGETS CRUD ---

def set_monthly_budget(user_id, category, monthly_limit):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO monthly_budgets (user_id, category, monthly_limit)
                VALUES (%s, %s, %s)
                ON CONFLICT (user_id, category) 
                DO UPDATE SET monthly_limit = EXCLUDED.monthly_limit;
            """, (user_id, category, monthly_limit))

def get_monthly_budgets(user_id):
    with get_connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("SELECT * FROM monthly_budgets WHERE user_id = %s ORDER BY category ASC", (user_id,))
            return cur.fetchall()

# --- HOME ASSETS CRUD ---

def add_home_asset(user_id, asset_name, category, purchase_date, purchase_price, depreciation_rate=0.00, is_appreciating=False, market_value_override=None):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO home_assets (user_id, asset_name, category, purchase_date, purchase_price, depreciation_rate, is_appreciating, market_value_override)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id;
            """, (user_id, asset_name, category, purchase_date, purchase_price, depreciation_rate, is_appreciating, market_value_override))
            return cur.fetchone()[0]

def update_home_asset_market_value(user_id, asset_id, market_value_override):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                UPDATE home_assets
                SET market_value_override = %s
                WHERE user_id = %s AND id = %s;
            """, (market_value_override, user_id, asset_id))

def get_home_assets(user_id):
    with get_connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("SELECT * FROM home_assets WHERE user_id = %s ORDER BY purchase_date DESC", (user_id,))
            return cur.fetchall()

def delete_home_asset(user_id, asset_id):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM home_assets WHERE user_id = %s AND id = %s", (user_id, asset_id))

def delete_monthly_budget(user_id, category):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM monthly_budgets WHERE user_id = %s AND category = %s", (user_id, category))

# --- INCOME CRUD ---

def add_income(user_id, income_date, amount, source, description):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO income (user_id, income_date, amount, source, description)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING id;
            """, (user_id, income_date, amount, source, description))
            return cur.fetchone()[0]

def get_income(user_id, start_date=None, end_date=None):
    with get_connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            query = "SELECT * FROM income WHERE user_id = %s"
            params = [user_id]
            if start_date:
                query += " AND income_date >= %s"
                params.append(start_date)
            if end_date:
                query += " AND income_date <= %s"
                params.append(end_date)
            query += " ORDER BY income_date DESC, id DESC"
            cur.execute(query, params)
            return cur.fetchall()

def delete_income(user_id, income_id):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM income WHERE user_id = %s AND id = %s", (user_id, income_id))

def get_user_income_sources(user_id):
    """Fetch distinct custom income sources a user has created."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT DISTINCT source FROM income WHERE user_id = %s ORDER BY source", (user_id,))
            return [row[0] for row in cur.fetchall()]

# --- FAMILY HUB & BILL SPLITS CRUD ---

def send_family_request(user_id, member_username):
    """Sends a family link request by looking up username."""
    member_clean = member_username.strip().lower()
    with get_connection() as conn:
        with conn.cursor() as cur:
            # 1. Get member ID
            cur.execute("SELECT id FROM users WHERE username = %s", (member_clean,))
            res = cur.fetchone()
            if not res:
                raise Exception(f"Username '{member_username}' not found.")
            
            member_id = res[0]
            if member_id == user_id:
                raise Exception("You cannot link with yourself!")
                
            # 2. Insert link as Pending
            cur.execute("""
                INSERT INTO family_links (user_id, member_id, status)
                VALUES (%s, %s, 'Pending')
                ON CONFLICT DO NOTHING;
            """, (user_id, member_id))
            return True

def get_family_requests(user_id):
    """Retrieves all pending links where this user is the recipient."""
    with get_connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("""
                SELECT fl.*, u.username as requester_name 
                FROM family_links fl
                JOIN users u ON fl.user_id = u.id
                WHERE fl.member_id = %s AND fl.status = 'Pending';
            """, (user_id,))
            return cur.fetchall()

def accept_family_request(user_id, requester_id):
    """Accepts a family link request and inserts a bi-directional reciprocal link."""
    with get_connection() as conn:
        conn.autocommit = False
        try:
            with conn.cursor() as cur:
                # 1. Update existing request to Linked
                cur.execute("""
                    UPDATE family_links 
                    SET status = 'Linked' 
                    WHERE user_id = %s AND member_id = %s;
                """, (requester_id, user_id))
                
                # 2. Insert reciprocal link for complete bidirectional queries
                cur.execute("""
                    INSERT INTO family_links (user_id, member_id, status)
                    VALUES (%s, %s, 'Linked')
                    ON CONFLICT (user_id, member_id) 
                    DO UPDATE SET status = 'Linked';
                """, (user_id, requester_id))
                
            conn.commit()
            return True
        except Exception as e:
            conn.rollback()
            raise e

def get_linked_family_members(user_id):
    """Fetch all fully linked family members for this user."""
    with get_connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("""
                SELECT fl.*, u.username as member_name 
                FROM family_links fl
                JOIN users u ON fl.member_id = u.id
                WHERE fl.user_id = %s AND fl.status = 'Linked';
            """, (user_id,))
            return cur.fetchall()

def delete_family_link(user_id, member_id):
    """Removes a family link bi-directionally."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                DELETE FROM family_links 
                WHERE (user_id = %s AND member_id = %s) 
                   OR (user_id = %s AND member_id = %s);
            """, (user_id, member_id, member_id, user_id))

def add_expense_split(expense_id, payer_id, debtor_id, amount):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO expense_splits (expense_id, payer_id, debtor_id, amount, status)
                VALUES (%s, %s, %s, %s, 'Unpaid')
                RETURNING id;
            """, (expense_id, payer_id, debtor_id, amount))
            return cur.fetchone()[0]

def get_user_expense_splits(user_id):
    """Gets splits where the user either owes money (debtor) or is owed money (payer)."""
    with get_connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("""
                SELECT es.*, e.description, e.amount as total_amount, e.expense_date,
                       up.username as payer_name, ud.username as debtor_name
                FROM expense_splits es
                JOIN expenses e ON es.expense_id = e.id
                JOIN users up ON es.payer_id = up.id
                JOIN users ud ON es.debtor_id = ud.id
                WHERE es.payer_id = %s OR es.debtor_id = %s
                ORDER BY e.expense_date DESC;
            """, (user_id, user_id))
            return cur.fetchall()

def update_split_status(split_id, status):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                UPDATE expense_splits 
                SET status = %s 
                WHERE id = %s;
            """, (status, split_id))

def execute_readonly_query(sql_query):
    """
    Executes a read-only SELECT query securely.
    Throws an exception if the query is not a SELECT statement or contains modifications.
    """
    clean_q = sql_query.strip().lower()
    
    # Remove block comments /*...*/ and line comments --...
    import re
    clean_q = re.sub(r'/\*.*?\*/', '', clean_q, flags=re.DOTALL)
    clean_q = re.sub(r'--.*?\n', '\n', clean_q)
    clean_q = clean_q.strip()
    
    # Check if the query is empty or doesn't start with select
    if not clean_q.startswith("select"):
        raise ValueError("Only SELECT statements are allowed for security reasons.")
        
    # Additional check: verify no semicolon-separated multi-statement queries
    if ";" in clean_q:
        parts = [p.strip() for p in clean_q.split(";") if p.strip()]
        if len(parts) > 1:
            raise ValueError("Multiple queries separated by semicolon are disallowed.")
            
    # Prohibit any modification keywords entirely to be extra secure
    blacklist = ["insert", "update", "delete", "drop", "alter", "create", "truncate", "grant", "revoke", "replace", "vacuum"]
    for word in blacklist:
        pattern = r'\b' + re.escape(word) + r'\b'
        if re.search(pattern, clean_q):
            raise ValueError(f"Prohibited SQL keyword detected: '{word}'")
            
    # Execute query
    with get_connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(sql_query)
            return cur.fetchall()
