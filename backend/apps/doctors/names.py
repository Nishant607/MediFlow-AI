import re

_PREFIX = re.compile(r'^(?:(?:dr\.?|doctor)\s+)+', re.IGNORECASE)


def bare_doctor_name(name, fallback='Doctor'):
    """Returns the name without a leading 'Dr.', so callers can add it exactly once."""
    return _PREFIX.sub('', (name or '').strip()).strip() or fallback
