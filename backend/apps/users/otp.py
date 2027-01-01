import secrets
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from apps.users.models import PasswordResetOTP

OTP_LIFETIME = timedelta(minutes=10)
MAX_OTP_ATTEMPTS = 5


def issue_otp(user):
    """Cancels earlier codes and returns a new 6-digit code."""
    code = f"{secrets.randbelow(900000) + 100000}"
    with transaction.atomic():
        PasswordResetOTP.objects.filter(user=user, is_used=False).update(is_used=True)
        PasswordResetOTP.objects.create(
            user=user, otp_code=code, expires_at=timezone.now() + OTP_LIFETIME
        )
    return code


def consume_otp(user, code):
    """
    Returns True and uses up the code if it is correct. A wrong guess is counted,
    and after MAX_OTP_ATTEMPTS even the correct code is refused.
    """
    with transaction.atomic():
        otp = (
            PasswordResetOTP.objects.select_for_update()
            .filter(user=user, is_used=False)
            .order_by('-created_at')
            .first()
        )
        if otp is None or not otp.is_valid() or otp.attempts >= MAX_OTP_ATTEMPTS:
            return False

        if not secrets.compare_digest(otp.otp_code.encode(), code.encode()):
            otp.attempts += 1
            otp.save(update_fields=['attempts'])
            return False

        otp.is_used = True
        otp.save(update_fields=['is_used'])
        return True
