import os
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime, date
from twilio.rest import Client
import db_manager

def send_email(subject, body, to_email, smtp_email, smtp_password):
    """Send an email notification using SMTP server (default Gmail)."""
    if not smtp_email or not smtp_password or "@gmail.com" not in smtp_email or "your_" in smtp_email or "your_" in smtp_password:
        return False, "SMTP email or app password is not configured in settings."
    if not to_email or "your_" in to_email:
        return False, "Receiver email address is not configured."

    try:
        msg = MIMEMultipart()
        msg['From'] = smtp_email
        msg['To'] = to_email
        msg['Subject'] = subject
        msg.attach(MIMEText(body, 'plain'))

        # Set up SMTP connection to Gmail
        server = smtplib.SMTP('smtp.gmail.com', 587)
        server.starttls()
        server.login(smtp_email, smtp_password)
        server.sendmail(smtp_email, to_email, msg.as_string())
        server.close()
        return True, "Email sent successfully"
    except Exception as e:
        return False, str(e)

def send_sms(body, to_mobile, account_sid, auth_token, twilio_number):
    """Send an SMS notification using Twilio client."""
    if not account_sid or not auth_token or not twilio_number or "your_" in account_sid or not to_mobile or "your_" in to_mobile:
        return False, "Twilio configuration missing (SID, Token, Twilio Number, or Receiver Mobile)."

    try:
        client = Client(account_sid, auth_token)
        message = client.messages.create(
            body=body,
            from_=twilio_number,
            to=to_mobile
        )
        return True, f"SMS sent successfully. SID: {message.sid}"
    except Exception as e:
        return False, str(e)

def check_and_send_due_bills(days_override=None):
    """
    Check the bills table for pending bills across all users.
    Trigger notification if:
    - Current date is within threshold days before due date OR bill is overdue.
    - email_sent/sms_sent flags are false.
    - Uses user-specific settings configured in PostgreSQL.
    """
    # Fetch pending bills across all users with user settings
    bills_with_settings = db_manager.get_all_pending_bills_with_settings()
    today = date.today()
    dispatched = 0

    for bill in bills_with_settings:
        bill_id = bill['id']
        bill_name = bill['bill_name']
        amount = float(bill['amount'])
        due_date = bill['due_date']
        
        # Determine notification threshold (prioritize manual override, else user settings, default to 3)
        days_threshold = days_override if days_override is not None else (bill['days_alert'] if bill['days_alert'] is not None else 3)
        
        # User credentials from settings join
        smtp_email = bill['smtp_email']
        smtp_password = bill['smtp_password']
        receiver_email = bill['receiver_email']
        
        twilio_sid = bill['twilio_account_sid']
        twilio_token = bill['twilio_auth_token']
        twilio_phone = bill['twilio_phone_number']
        receiver_mobile = bill['receiver_mobile']

        # Convert string date to date object if necessary
        if isinstance(due_date, str):
            due_date = datetime.strptime(due_date, "%Y-%m-%d").date()

        days_remaining = (due_date - today).days

        # Trigger if due within threshold, or already overdue
        if days_remaining <= days_threshold:
            if days_remaining < 0:
                subject = f"OVERDUE Bill Alert: {bill_name}"
                body = f"URGENT: Your bill for '{bill_name}' (Amount: ₹{amount:.2f}) was due on {due_date} and is now overdue by {abs(days_remaining)} days!"
            else:
                subject = f"Upcoming Bill Alert: {bill_name}"
                body = f"Reminder: Your bill for '{bill_name}' (Amount: ₹{amount:.2f}) is due on {due_date} in {days_remaining} days."

            # 1. Send Email
            if not bill['email_sent']:
                email_success, email_res = send_email(subject, body, receiver_email, smtp_email, smtp_password)
                if email_success:
                    db_manager.update_bill_notification_status(bill_id, email_sent=True)
                    db_manager.log_notification(bill_id, 'Email', 'Success')
                    dispatched += 1
                else:
                    db_manager.log_notification(bill_id, 'Email', 'Failed', email_res)
                    print(f"Failed to send email for bill {bill_name}: {email_res}")

            # 2. Send SMS
            if not bill['sms_sent']:
                sms_success, sms_res = send_sms(body, receiver_mobile, twilio_sid, twilio_token, twilio_phone)
                if sms_success:
                    db_manager.update_bill_notification_status(bill_id, sms_sent=True)
                    db_manager.log_notification(bill_id, 'SMS', 'Success')
                    dispatched += 1
                else:
                    db_manager.log_notification(bill_id, 'SMS', 'Failed', sms_res)
                    print(f"Failed to send SMS for bill {bill_name}: {sms_res}")

    return dispatched
