import hashlib

from rest_framework.throttling import AnonRateThrottle, SimpleRateThrottle


class RegistrationThrottle(AnonRateThrottle):
    scope = 'registration'


class LoginThrottle(AnonRateThrottle):
    rate = '5/minute'


class PasswordResetThrottle(AnonRateThrottle):
    scope = 'password_reset'


class _AccountThrottle(SimpleRateThrottle):
    """
    Limits attempts per submitted email address. Unlike the client IP, which can be
    faked through X-Forwarded-For, the attacked account cannot be disguised.
    """

    def get_cache_key(self, request, view):
        email = str(request.data.get('email') or '').strip().lower()
        if not email:
            return None
        ident = hashlib.sha256(email.encode()).hexdigest()
        return self.cache_format % {'scope': self.scope, 'ident': ident}


class LoginAccountThrottle(_AccountThrottle):
    scope = 'login_account'
    rate = '10/minute'


class PasswordResetAccountThrottle(_AccountThrottle):
    scope = 'password_reset_account'
    rate = '5/hour'
