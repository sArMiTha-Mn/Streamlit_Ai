"""Real OTP delivery. Email goes through SMTP, SMS through Twilio.
If a channel is not configured we raise an error - we NEVER pretend to send a code."""
import asyncio
import smtplib
from email.message import EmailMessage
import httpx
from ..config import settings


class OtpDeliveryError(Exception):
    pass


def _send_email_sync(to: str, code: str):
    msg = EmailMessage()
    msg["Subject"] = "Your Nova AI verification code"
    msg["From"] = settings.smtp_from or settings.smtp_user
    msg["To"] = to
    minutes = settings.otp_ttl_seconds // 60
    msg.set_content(f"Your Nova AI code is {code}. It expires in {minutes} minutes.\n"
                    "If you did not request it, you can ignore this email.")
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=20) as s:
        if settings.smtp_use_tls:
            s.starttls()
        if settings.smtp_user:
            s.login(settings.smtp_user, settings.smtp_password)
        s.send_message(msg)


async def send_email_otp(to: str, code: str):
    if not (settings.smtp_host and (settings.smtp_from or settings.smtp_user)):
        raise OtpDeliveryError("Email sending is not configured on the server (set the SMTP_* values in .env).")
    try:
        await asyncio.to_thread(_send_email_sync, to, code)
    except Exception as e:  # smtplib raises many different errors
        raise OtpDeliveryError(f"Could not send the email code ({type(e).__name__}). Check the SMTP settings.") from e


async def send_sms_otp(to: str, code: str):
    if not (settings.twilio_account_sid and settings.twilio_auth_token and settings.twilio_from_number):
        raise OtpDeliveryError("SMS sending is not configured on the server (set the TWILIO_* values in .env).")
    url = f"https://api.twilio.com/2010-04-01/Accounts/{settings.twilio_account_sid}/Messages.json"
    body = f"Your Nova AI code is {code}. It expires in {settings.otp_ttl_seconds // 60} minutes."
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            r = await client.post(url, data={"To": to, "From": settings.twilio_from_number, "Body": body},
                                  auth=(settings.twilio_account_sid, settings.twilio_auth_token))
    except httpx.HTTPError as e:
        raise OtpDeliveryError("Could not reach the SMS service.") from e
    if r.status_code >= 300:
        raise OtpDeliveryError("The SMS service rejected the message. Check the phone number and Twilio settings.")
