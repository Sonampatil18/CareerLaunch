
import os
import smtplib
from email.mime.text import MIMEText

# Gmail Configuration
EMAIL = "sonu1jan2005sonwane@gmail.com"
PASSWORD = os.getenv("GMAIL_APP_PASSWORD")

# Check App Password
print("App Password variable set:", bool(PASSWORD))

if not PASSWORD:
    print("ERROR: App Password environment variable is missing.")
    exit()

# Remove spaces from App Password
PASSWORD = PASSWORD.replace(" ", "")

# Create Test Email
message = MIMEText(
    "CareerLaunch SMTP authentication test."
)

message["Subject"] = "CareerLaunch Email Test"
message["From"] = EMAIL
message["To"] = EMAIL

# Send Email
try:
    with smtplib.SMTP(
        "smtp.gmail.com",
        587,
        timeout=30
    ) as server:

        server.ehlo()
        server.starttls()
        server.ehlo()

        print("TLS successful. Testing login...")

        server.login(EMAIL, PASSWORD)

        print("GMAIL LOGIN SUCCESSFUL!")

        server.send_message(message)

        print("TEST EMAIL SENT SUCCESSFULLY!")

except Exception as e:
    print("EMAIL TEST ERROR:", repr(e))
