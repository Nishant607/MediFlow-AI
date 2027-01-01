"""Shortcut for `python manage.py seed_demo_data` (local development)."""
import os

import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings.dev')
django.setup()

from django.core.management import call_command  # noqa: E402

if __name__ == '__main__':
    call_command('seed_demo_data')
