import json
import logging
import urllib.request
import urllib.error
from django.conf import settings
from django.core.mail import send_mail

logger = logging.getLogger(__name__)


def dispatch_email(recipient_email, subject, plain_text, html_content=None, from_email=None):
    """
    Robust multi-channel email dispatcher:
    1. Checks for HTTP-based email APIs first (Resend / Brevo) which work on Port 443 (HTTPS allowed on Render Free Tier).
    2. Falls back to Django SMTP (Port 587/465) with a 4s connection timeout.
    3. If all fail or in dev mode, returns False so caller can handle gracefully.
    """
    sender = from_email or getattr(settings, 'DEFAULT_FROM_EMAIL', 'care.mediflow@gmail.com')

    # Channel 1: Brevo HTTP API (Port 443 - Can send to ANY email without custom domain verification!)
    brevo_api_key = getattr(settings, 'BREVO_API_KEY', '')
    if brevo_api_key:
        try:
            sender_email = getattr(settings, 'BREVO_SENDER_EMAIL', '') or getattr(settings, 'EMAIL_HOST_USER', '') or 'care.mediflow@gmail.com'
            sender_name = getattr(settings, 'BREVO_SENDER_NAME', 'MediFlow AI Care')
            payload = {
                "sender": {"name": sender_name, "email": sender_email},
                "to": [{"email": recipient_email}],
                "subject": subject,
                "textContent": plain_text,
            }
            if html_content:
                payload["htmlContent"] = html_content
            req = urllib.request.Request(
                "https://api.brevo.com/v3/smtp/email",
                data=json.dumps(payload).encode('utf-8'),
                headers={
                    "api-key": brevo_api_key,
                    "Accept": "application/json",
                    "Content-Type": "application/json",
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
                }
            )
            with urllib.request.urlopen(req, timeout=5) as resp:
                if resp.status in (200, 201):
                    logger.info("Email dispatched successfully via Brevo to %s", recipient_email)
                    return True
        except urllib.error.HTTPError as http_err:
            try:
                err_body = http_err.read().decode('utf-8')
            except Exception:
                err_body = str(http_err)
            logger.warning("Brevo HTTP API dispatch HTTP %s: %s", http_err.code, err_body)
        except Exception as e:
            logger.warning("Brevo HTTP API dispatch error: %s", e)

    # Channel 2: Resend HTTP API (Port 443 - Sends to account owner or verified domain)
    resend_api_key = getattr(settings, 'RESEND_API_KEY', '') or getattr(settings, 'RESEND_KEY', '')
    if resend_api_key:
        try:
            from_address = getattr(settings, 'RESEND_FROM_EMAIL', '') or "MediFlow Care <onboarding@resend.dev>"
            payload = {
                "from": from_address,
                "to": [recipient_email],
                "subject": subject,
                "text": plain_text,
            }
            if html_content:
                payload["html"] = html_content
            req = urllib.request.Request(
                "https://api.resend.com/emails",
                data=json.dumps(payload).encode('utf-8'),
                headers={
                    "Authorization": f"Bearer {resend_api_key}",
                    "Content-Type": "application/json",
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
                }
            )
            with urllib.request.urlopen(req, timeout=5) as resp:
                if resp.status in (200, 201):
                    logger.info("Email dispatched successfully via Resend to %s", recipient_email)
                    return True
        except Exception as e:
            logger.warning("Resend HTTP API dispatch error: %s", e)

    # Channel 3: Standard Django Email Backend (SMTP or Console)
    try:
        send_mail(
            subject=subject,
            message=plain_text,
            from_email=sender,
            recipient_list=[recipient_email],
            html_message=html_content,
            fail_silently=False
        )
        logger.info("Email dispatched via Django backend to %s", recipient_email)
        return True
    except Exception as smtp_err:
        logger.warning("Django email backend dispatch error: %s", smtp_err)
        return False
