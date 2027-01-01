import os
from datetime import time

CLINIC_START_TIME = time(9, 0)
CLINIC_END_TIME = time(17, 0)
SLOT_DURATION_MINUTES = 30

# The clinic is closed on Sundays. Set ALLOW_ALL_DAYS=True to open it every day, for example for a demo.
# Each doctor's own working days always apply.
ALLOW_ALL_DAYS = os.environ.get('ALLOW_ALL_DAYS', 'False').lower() in ('true', '1')

CLINIC_CLOSED_WEEKDAY = -1 if ALLOW_ALL_DAYS else 6  # 0=Monday, 6=Sunday, -1=Never closed

