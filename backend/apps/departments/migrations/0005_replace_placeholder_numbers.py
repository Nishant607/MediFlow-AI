from django.db import migrations


def replace_placeholders(apps, schema_editor):
    """
    The seeded contacts had made-up numbers (000-000-...), which are dangerous in an emergency.
    Use India's national ambulance number, and hide the department until it has a real number.
    Numbers an admin has already corrected are left alone.
    """
    EmergencyContact = apps.get_model('departments', 'EmergencyContact')
    EmergencyContact.objects.filter(name='Ambulance Service', phone_number='000-000-0001').update(phone_number='108')
    EmergencyContact.objects.filter(
        name='Hospital Emergency Department', phone_number='000-000-0000'
    ).update(is_active=False)


class Migration(migrations.Migration):

    dependencies = [('departments', '0004_seed_emergency_contacts')]

    operations = [migrations.RunPython(replace_placeholders, migrations.RunPython.noop)]
