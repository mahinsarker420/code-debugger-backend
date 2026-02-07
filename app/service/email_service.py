from fastapi_mail import FastMail, MessageSchema, ConnectionConfig
from pydantic import BaseModel, EmailStr 
from typing import List
import os
from dotenv import load_dotenv
import logging
from ..schemas import EmailSchema

load_dotenv()

logger = logging.getLogger(__name__)


# Email configuration
print("\n=== EMAIL CONFIGURATION DEBUG ===")
print(f"MAIL_USERNAME: {os.getenv('MAIL_USERNAME')}")
print(f"MAIL_PASSWORD: {'SET' if os.getenv('MAIL_PASSWORD') else 'NOT SET'}")
print(f"MAIL_FROM: {os.getenv('MAIL_FROM')}")
print(f"MAIL_PORT: {os.getenv('MAIL_PORT', 587)}")
print(f"MAIL_SERVER: {os.getenv('MAIL_SERVER', 'smtp.gmail.com')}")
print("================================\n")

try:
    conf = ConnectionConfig(
        MAIL_USERNAME=os.getenv("MAIL_USERNAME"),
        MAIL_PASSWORD=os.getenv("MAIL_PASSWORD"),
        MAIL_FROM=os.getenv("MAIL_FROM"),
        MAIL_PORT=int(os.getenv("MAIL_PORT", 587)),
        MAIL_SERVER=os.getenv("MAIL_SERVER", "smtp.gmail.com"),
        MAIL_STARTTLS=True,
        MAIL_SSL_TLS=False,
        USE_CREDENTIALS=True,
        VALIDATE_CERTS=True
    )
    logger.info("✓ Email configuration loaded successfully")
except Exception as e:
    logger.error(f"✗ Email configuration error: {str(e)}")
    logger.error(f"Error type: {type(e).__name__}")
    import traceback
    logger.error(f"Traceback: {traceback.format_exc()}")
    conf = None

async def send_reset_email(email: str, reset_link: str):
    """Send password reset email"""
    if not conf:
        logger.error("Email configuration is not set up properly")
        raise Exception("Email service is not configured")
    
    # Debug: Log configuration details (without passwords)
    logger.info(f"Email config - Server: {os.getenv('MAIL_SERVER')}, Port: {os.getenv('MAIL_PORT')}, From: {os.getenv('MAIL_FROM')}")
    
    html = f"""
    <html>
    <body>
        <h2>Password Reset Request</h2>
        <p>You requested a password reset for your CodeDebugger account.</p>
        <p>Click the link below to reset your password:</p>
        <a href="{reset_link}" style="background-color: #f97316; color: white; padding: 10px 20px; text-decoration: none; border-radius: 5px;">Reset Password</a>
        <p>This link will expire in 15 minutes.</p>
        <p>If you didn't request this reset, please ignore this email.</p>
        <br>
        <p>Best regards,<br>CodeDebugger Team</p>
    </body>
    </html>
    """

    message = MessageSchema(
        subject="Password Reset - CodeDebugger",
        recipients=[email],
        body=html,
        subtype="html"
    )

    try:
        fm = FastMail(conf)
        await fm.send_message(message)
        logger.info(f"✓ Reset email sent successfully to {email}")
    except Exception as e:
        logger.error(f"✗ Failed to send reset email to {email}: {str(e)}")
        logger.error(f"Error type: {type(e).__name__}")
        raise