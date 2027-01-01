from django.core.exceptions import ImproperlyConfigured

from .base import *

DEBUG = env.bool('DEBUG', default=False)

# Anyone who knows the key can forge login tokens, so never run with a public one.
if not DEBUG and (not SECRET_KEY or SECRET_KEY.startswith('django-insecure-')):
    raise ImproperlyConfigured(
        'Set the SECRET_KEY environment variable to a long random value before running in production.'
    )

# The hosting platform ends HTTPS at its proxy and passes the scheme in this header.
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
