"""Lightweight SMTP helper used when Celery notification workers are not running."""
from __future__ import annotations

import os
import smtplib
from email.message import EmailMessage
from typing import Optional


def smtp_configured() -> bool:
    return bool(os.getenv('SMTP_HOST') and os.getenv('SMTP_USERNAME') and os.getenv('SMTP_PASSWORD'))


def send_email(to_address: str, subject: str, body: str, html: Optional[str] = None) -> dict:
    if not to_address:
        return {'success': False, 'error': 'missing recipient'}
    if not smtp_configured():
        return {'success': False, 'error': 'SMTP not configured', 'stub': True}

    host = os.getenv('SMTP_HOST')
    port = int(os.getenv('SMTP_PORT', '587'))
    username = os.getenv('SMTP_USERNAME')
    password = os.getenv('SMTP_PASSWORD')
    from_address = os.getenv('SMTP_FROM', username)
    use_tls = os.getenv('SMTP_USE_TLS', 'true').lower() in ('1', 'true', 'yes')

    message = EmailMessage()
    message['Subject'] = subject
    message['From'] = from_address
    message['To'] = to_address
    message.set_content(body)
    if html:
        message.add_alternative(html, subtype='html')

    try:
        with smtplib.SMTP(host, port, timeout=20) as smtp:
            if use_tls:
                smtp.starttls()
            smtp.login(username, password)
            smtp.send_message(message)
        return {'success': True}
    except Exception as exc:
        return {'success': False, 'error': str(exc)}
