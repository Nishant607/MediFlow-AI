import os
import logging
from django.core.wsgi import get_wsgi_application

logger = logging.getLogger(__name__)

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings.prod')

application = get_wsgi_application()

# Automatically ensure pending database migrations are applied on deployment startup
try:
    from django.core.management import call_command
    call_command('migrate', interactive=False)
    logger.info("Startup database migrations applied successfully.")
except Exception as e:
    logger.warning("Startup database migration check warning: %s", e)

