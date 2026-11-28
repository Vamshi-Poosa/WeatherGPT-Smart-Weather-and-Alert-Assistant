"""Transactional email helper using SMTP when configured."""

from __future__ import annotations

import logging
import smtplib
from email.message import EmailMessage
from typing import Any

from flask import current_app

logger = logging.getLogger(__name__)


def _is_smtp_configured() -> bool:
    return bool(
        current_app.config.get("SMTP_HOST")
        and current_app.config.get("SMTP_USER")
        and current_app.config.get("SMTP_PASSWORD")
    )


def send_email(*, to_email: str, subject: str, text_body: str, html_body: str | None = None) -> dict[str, Any]:
    """Send an email via configured SMTP server; gracefully report if unconfigured."""
    if not _is_smtp_configured():
        logger.info("SMTP not configured; skipping email to %s (%s).", to_email, subject)
        return {"sent": False, "reason": "smtp_not_configured"}

    host = current_app.config["SMTP_HOST"]
    port = int(current_app.config.get("SMTP_PORT", 587))
    username = current_app.config["SMTP_USER"]
    password = current_app.config["SMTP_PASSWORD"]
    from_email = current_app.config.get("SMTP_FROM_EMAIL") or username
    use_tls = bool(current_app.config.get("SMTP_USE_TLS", True))

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = f"WeatherGPT <{from_email}>"
    msg["To"] = to_email
    msg.set_content(text_body)
    if html_body:
        msg.add_alternative(html_body, subtype="html")

    try:
        if port == 465:
            with smtplib.SMTP_SSL(host, port, timeout=8) as server:
                server.ehlo()
                server.login(username, password)
                server.send_message(msg)
        else:
            with smtplib.SMTP(host, port, timeout=8) as server:
                server.ehlo()
                if use_tls:
                    server.starttls()
                    server.ehlo()
                server.login(username, password)
                server.send_message(msg)
        logger.info("Email sent to %s (%s).", to_email, subject)
        return {"sent": True, "reason": None}
    except Exception as exc:
        logger.warning("Failed to send email to %s: %s", to_email, exc)
        return {"sent": False, "reason": "smtp_delivery_failed"}


def send_welcome_email(*, to_email: str, name: str) -> dict[str, Any]:
    """Send a welcome email after user registration."""
    subject = "Welcome to WeatherGPT!"
    text_body = (
        f"Hi {name},\n\n"
        "Your WeatherGPT account is now active. You can plan weather-aware routes, "
        "check live conditions and traffic, and manage custom weather alerts.\n\n"
        "Safe travels,\nWeatherGPT Team"
    )
    html_body = (
        f"<p>Hi <strong>{name}</strong>,</p>"
        "<p>Your <strong>WeatherGPT</strong> account is now active. You can plan "
        "weather-aware routes, monitor live weather and traffic, and manage custom alerts.</p>"
        "<p>Safe travels,<br/>WeatherGPT Team</p>"
    )
    return send_email(to_email=to_email, subject=subject, text_body=text_body, html_body=html_body)


def send_otp_email(*, to_email: str, name: str, otp_code: str) -> dict[str, Any]:
    """Send a 6-digit email verification OTP code."""
    subject = "Your WeatherGPT Verification Code"
    text_body = (
        f"Hi {name},\n\n"
        f"Your WeatherGPT email verification OTP is: {otp_code}\n"
        "This code expires in 10 minutes.\n\n"
        "If you did not create a WeatherGPT account, you can ignore this email.\n"
    )
    html_body = (
        f"<p>Hi <strong>{name}</strong>,</p>"
        "<p>Your <strong>WeatherGPT</strong> email verification OTP is:</p>"
        f"<p style='font-size:24px;font-weight:bold;letter-spacing:4px;'>{otp_code}</p>"
        "<p>This code expires in 10 minutes.</p>"
    )
    return send_email(to_email=to_email, subject=subject, text_body=text_body, html_body=html_body)


def send_password_reset_email(*, to_email: str, name: str, reset_code: str) -> dict[str, Any]:
    """Send a short-lived password reset verification code."""
    subject = "WeatherGPT Password Reset Code"
    text_body = (
        f"Hi {name},\n\n"
        f"Your WeatherGPT password reset code is: {reset_code}\n"
        "This code expires in 15 minutes. If you did not request this, you can ignore this email.\n"
    )
    html_body = (
        f"<p>Hi <strong>{name}</strong>,</p>"
        f"<p>Your WeatherGPT password reset code is: <strong>{reset_code}</strong></p>"
        "<p>This code expires in 15 minutes. If you did not request this, you can ignore this email.</p>"
    )
    return send_email(to_email=to_email, subject=subject, text_body=text_body, html_body=html_body)

