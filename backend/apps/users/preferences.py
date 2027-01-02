"""Account settings that are kept on the server, per role. Switches are on until turned off."""
from rest_framework import serializers

SWITCHES = {
    'patient': ('email_reminders', 'email_updates'),
    'doctor': ('email_bookings', 'email_reminders', 'show_assistant'),
    'admin': ('email_doctor_registrations', 'email_feedback'),
}
TEXTS = {
    'patient': ('preferred_language',),
    'doctor': ('phone', 'license_number'),
    'admin': ('phone', 'title'),
}


def get_preferences(user):
    saved = user.preferences or {}
    return {
        **{key: saved.get(key, True) for key in SWITCHES[user.role]},
        **{key: saved.get(key, '') for key in TEXTS[user.role]},
    }


def clean_preferences(user, data):
    """Returns the saved preferences with the changes in `data`. Unknown keys are refused."""
    if not isinstance(data, dict):
        raise serializers.ValidationError('Settings must be an object.')
    cleaned = dict(user.preferences or {})
    for key, value in data.items():
        if key in SWITCHES[user.role]:
            cleaned[key] = serializers.BooleanField().run_validation(value)
        elif key in TEXTS[user.role]:
            cleaned[key] = serializers.CharField(max_length=100, allow_blank=True).run_validation(value)
        else:
            raise serializers.ValidationError(f'Unknown setting: {key}')
    return cleaned


def wants_email(user, switch):
    return bool(user.email) and (user.preferences or {}).get(switch, True)
