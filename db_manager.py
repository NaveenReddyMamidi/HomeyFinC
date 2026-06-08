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

def get_connection(dbname=None):
    """Establish a connection to the PostgreSQL database."""
    if dbname is None:
        dbname = DB_NAME
    return psycopg2.connect(
        host=DB_HOST,
        port=DB_PORT,
        user=DB_USER,
        password=DB_PASSWORD,
        dbname=dbname
    )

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
