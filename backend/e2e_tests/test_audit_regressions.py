"""Regression tests for the defects listed in docs/MASTER_FIX_PROMPT.md."""
import datetime
import os
import subprocess
import sys
from unittest import mock

import pytest
from django.conf import settings as django_settings
from django.core import mail
from django.core.cache import cache
from django.core.files.base import ContentFile
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APIClient

from apps.ai_assistant.models import ReportSummary
from apps.ai_assistant.services.llm_client import UNAVAILABLE_MESSAGE, get_llm_response
from apps.appointments.models import Appointment
from apps.appointments.services import get_available_slots
from apps.audit.models import AuditLog
from apps.doctors.models import DoctorProfile
from apps.doctors.names import bare_doctor_name
from apps.medical_records.models import MedicalReport, Prescription
from apps.notifications.models import Notification
from apps.patients.models import PatientProfile
from apps.users.models import User
from apps.users.otp import MAX_OTP_ATTEMPTS, issue_otp

pytestmark = pytest.mark.django_db
PASSWORD = 'Sunrise#4821'


@pytest.fixture(autouse=True)
def clear_throttles():
    cache.clear()
    yield
    cache.clear()


def next_weekday(weekday):
    day = timezone.localdate() + datetime.timedelta(days=1)
    while day.weekday() != weekday:
        day += datetime.timedelta(days=1)
    return day


def make_doctor(name, approved=True):
    user = User.objects.create_user(f'{name}@example.com', PASSWORD, f'Dr. {name.title()}', 'doctor')
    return DoctorProfile.objects.create(
        user=user, specialization='General', qualification='MBBS',
        available_time='Mon-Fri, 9AM-5PM', is_approved=approved,
    )


@pytest.fixture
def patient():
    user = User.objects.create_user('pat@example.com', PASSWORD, 'Pat Kumar', 'patient')
    return PatientProfile.objects.create(user=user)


@pytest.fixture
def doctor():
    return make_doctor('asha')


@pytest.fixture
def patient_client(patient):
    client = APIClient()
    client.force_authenticate(patient.user)
    return client


@pytest.fixture
def admin_client():
    client = APIClient()
    client.force_authenticate(User.objects.create_user('boss@example.com', PASSWORD, 'Boss', 'admin'))
    return client


def book(client, doctor, date, time='10:00', **extra):
    return client.post('/api/appointments/', {
        'doctor_id': doctor.id, 'appointment_date': str(date), 'appointment_time': time, **extra
    }, format='json')


def login(email, password=PASSWORD, **headers):
    return APIClient().post('/api/auth/login/', {'email': email, 'password': password}, **headers)


# ── Security ─────────────────────────────────────────────────

def test_seed_creates_no_accounts_without_configured_passwords(settings):
    settings.DEBUG = False
    with mock.patch.dict(os.environ):
        for role in ('ADMIN', 'DOCTOR', 'PATIENT'):
            os.environ.pop(f'DEMO_{role}_PASSWORD', None)
        call_command('seed_demo_data')
    assert not User.objects.exists()


def test_seed_keeps_changed_password_and_replaces_public_one(settings):
    settings.DEBUG = True
    call_command('seed_demo_data')
    admin = User.objects.get(email='admin@mediflow.ai')
    assert admin.check_password('Admin@123')

    settings.DEBUG = False
    with mock.patch.dict(os.environ, {'DEMO_ADMIN_PASSWORD': 'Private#7731'}):
        call_command('seed_demo_data')
        admin.refresh_from_db()
        assert admin.check_password('Private#7731')

        admin.set_password('OwnerChoice#55')
        admin.save()
        call_command('seed_demo_data')
        admin.refresh_from_db()
        assert admin.check_password('OwnerChoice#55')


def test_login_never_seeds_accounts():
    login('admin@mediflow.ai', 'Admin@123')
    assert not User.objects.exists()


@pytest.mark.parametrize('via_settings_page', [False, True])
def test_correct_otp_is_refused_after_too_many_guesses(patient, patient_client, via_settings_page):
    code = issue_otp(patient.user)

    def attempt(value):
        if via_settings_page:
            return patient_client.patch('/api/auth/me/', {'reset_otp': value, 'new_password': 'Moonlight#92'})
        return APIClient().post('/api/auth/reset-password/', {
            'email': 'pat@example.com', 'otp': value, 'new_password': 'Moonlight#92'
        })

    for _ in range(MAX_OTP_ATTEMPTS):
        assert attempt('000000').status_code == 400
    assert attempt(code).status_code == 400
    patient.user.refresh_from_db()
    assert patient.user.check_password(PASSWORD)


def test_otp_from_settings_page_changes_password_once(patient, patient_client):
    code = issue_otp(patient.user)
    body = {'reset_otp': code, 'new_password': 'Moonlight#92'}
    assert patient_client.patch('/api/auth/me/', body).status_code == 200
    patient.user.refresh_from_db()
    assert patient.user.check_password('Moonlight#92')
    assert patient_client.patch('/api/auth/me/', body).status_code == 400


def test_reset_requests_are_limited_per_account(patient):
    codes = [
        APIClient().post('/api/auth/forgot-password/', {'email': 'pat@example.com'},
                         HTTP_X_FORWARDED_FOR=f'10.0.0.{i}').status_code
        for i in range(6)
    ]
    assert codes == [200] * 5 + [429]


def test_faking_the_ip_does_not_avoid_the_login_limit(patient):
    codes = [login('pat@example.com', 'wrong', HTTP_X_FORWARDED_FOR=f'10.0.0.{i}').status_code for i in range(11)]
    assert codes[-1] == 429


def test_invalid_forwarded_ip_is_not_stored(patient):
    assert login('pat@example.com', HTTP_X_FORWARDED_FOR='not-an-ip').status_code == 200
    assert AuditLog.objects.get(action='LOGIN_SUCCESS').ip_address is None


def test_migrate_endpoint_is_gone():
    assert APIClient().get('/api/system/migrate/').status_code == 404


def test_cors_allows_only_known_origins():
    unknown = APIClient().get('/api/departments/', HTTP_ORIGIN='https://unknown.example')
    assert 'access-control-allow-origin' not in unknown.headers
    known = APIClient().get('/api/departments/', HTTP_ORIGIN=django_settings.FRONTEND_URL)
    assert known.headers['access-control-allow-origin'] == django_settings.FRONTEND_URL


def test_weak_passwords_are_refused_everywhere(patient, patient_client):
    response = APIClient().post('/api/auth/register/patient/', {
        'email': 'new@example.com', 'name': 'New', 'password': '123456'
    })
    assert response.status_code == 400
    assert 'password' in response.data

    code = issue_otp(patient.user)
    assert APIClient().post('/api/auth/reset-password/', {
        'email': 'pat@example.com', 'otp': code, 'new_password': '123456'
    }).status_code == 400
    assert patient_client.patch('/api/auth/me/', {
        'current_password': PASSWORD, 'new_password': '123456'
    }).status_code == 400


def test_user_text_is_escaped_in_emails(patient, patient_client, doctor):
    patient.user.full_name = '<b>Pat</b>'
    patient.user.save()
    book(patient_client, doctor, next_weekday(0), reason='<a href="http://bad.example">Click</a>')
    html = ''.join(body for message in mail.outbox for body, _ in message.alternatives)
    assert '<a href="http://bad.example">' not in html
    assert '<b>Pat</b>' not in html
    assert '&lt;b&gt;Pat&lt;/b&gt;' in html
    assert "font-weight: 700;'>Confirmed</span>" in html  # Our own markup still renders.


@pytest.mark.parametrize('key, starts', [('django-insecure-abc', False), ('', False), ('k7' * 30, True)])
def test_production_refuses_a_public_secret_key(key, starts):
    env = {**os.environ, 'DJANGO_SETTINGS_MODULE': 'config.settings.prod', 'SECRET_KEY': key, 'DEBUG': 'False'}
    result = subprocess.run(
        [sys.executable, '-c', 'from django.conf import settings; settings.DEBUG'],
        cwd=django_settings.BASE_DIR, env=env, capture_output=True, text=True,
    )
    assert (result.returncode == 0) is starts, result.stderr


# ── Behaviour ────────────────────────────────────────────────

def test_booking_and_cancelling_notify_each_person_once(patient, patient_client, doctor):
    appointment_id = book(patient_client, doctor, next_weekday(0)).data['appointment']['id']
    for user in (patient.user, doctor.user):
        assert Notification.objects.filter(user=user, notification_type='APPOINTMENT_BOOKED').count() == 1
    assert len(mail.outbox) == 2

    mail.outbox.clear()
    patient_client.patch(f'/api/appointments/{appointment_id}/cancel/')
    Appointment.objects.get(pk=appointment_id).save()  # A later save must not notify again.
    for user in (patient.user, doctor.user):
        assert Notification.objects.filter(user=user, notification_type='APPOINTMENT_CANCELLED').count() == 1
    assert len(mail.outbox) == 2


def test_email_links_and_doctor_name(patient_client, doctor):
    book(patient_client, doctor, next_weekday(0))
    text = ''.join(message.body for message in mail.outbox)
    assert '/doctor/schedule' in text
    assert '/doctor/appointments' not in text
    assert 'Dr. Asha' in text
    assert 'Dr. Dr.' not in text


@pytest.mark.parametrize('raw, expected', [
    ('Dr. Asha', 'Asha'), ('dr asha', 'asha'), ('Dr. Dr. Asha', 'Asha'), ('Drew', 'Drew'), ('', 'Doctor'),
])
def test_bare_doctor_name(raw, expected):
    assert bare_doctor_name(raw) == expected


def test_llm_uses_the_configured_model(settings):
    settings.GROQ_API_KEY, settings.GROQ_MODEL = 'test-key', 'some/model'
    with mock.patch('apps.ai_assistant.services.llm_client.Groq') as groq:
        create = groq.return_value.chat.completions.create
        create.return_value.choices = [mock.Mock(message=mock.Mock(content='Hello'))]
        assert get_llm_response(['context'], 'question') == 'Hello'
        assert create.call_args.kwargs['model'] == 'some/model'
        create.return_value.choices = [mock.Mock(message=mock.Mock(content=None))]
        assert get_llm_response(['context'], 'question') == UNAVAILABLE_MESSAGE


def test_ai_failure_is_not_kept_as_the_summary(patient, patient_client, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    report = MedicalReport.objects.create(patient=patient, title='Blood', file=ContentFile(b'Hb 12', name='a.txt'))
    ReportSummary.objects.create(report=report, summary_text=UNAVAILABLE_MESSAGE)  # Left by the old bug.
    url = f'/api/ai-assistant/reports/{report.id}/summarize/'
    target = 'apps.ai_assistant.services.report_summarizer.get_llm_response'

    with mock.patch(target, return_value=UNAVAILABLE_MESSAGE):
        patient_client.post(url)
    with mock.patch(target, return_value='A clear summary') as llm:
        assert patient_client.post(url).data['summary'] == 'A clear summary'
        assert patient_client.post(url).data['summary'] == 'A clear summary'
        assert llm.call_count == 1


def test_only_pending_doctors_can_be_rejected(admin_client, patient, doctor):
    appointment = Appointment.objects.create(
        patient=patient, doctor=doctor, appointment_date=timezone.localdate(),
        appointment_time='10:00', status='COMPLETED',
    )
    Prescription.objects.create(appointment=appointment, doctor=doctor, patient=patient)
    assert admin_client.delete(f'/api/doctors/{doctor.id}/reject/').status_code == 400
    assert Prescription.objects.exists()

    pending = make_doctor('ravi', approved=False)
    assert admin_client.delete(f'/api/doctors/{pending.id}/reject/').status_code == 200
    assert not User.objects.filter(email='ravi@example.com').exists()
    assert AuditLog.objects.filter(action='DOCTOR_REJECTED').count() == 1


def test_email_is_case_insensitive():
    body = {'name': 'Rahul', 'password': PASSWORD}
    register = '/api/auth/register/patient/'
    assert APIClient().post(register, {**body, 'email': 'Rahul@Gmail.com'}).status_code == 201
    assert APIClient().post(register, {**body, 'email': 'rahul@gmail.com'}).status_code == 400
    assert login('RAHUL@gmail.com').status_code == 200


def test_account_stored_with_capitals_can_still_log_in(patient):
    User.objects.filter(pk=patient.user.pk).update(email='Old.User@example.com')
    assert login('old.user@example.com').status_code == 200


def test_sunday_and_doctor_days_off_are_closed(patient_client, doctor):
    assert book(patient_client, doctor, next_weekday(6)).status_code == 400
    assert book(patient_client, doctor, next_weekday(5)).status_code == 400
    with mock.patch('apps.appointments.services.CLINIC_CLOSED_WEEKDAY', -1):
        assert book(patient_client, doctor, next_weekday(6)).status_code == 400


def test_last_slot_ends_at_closing_time(patient_client, doctor):
    slots = get_available_slots(doctor, next_weekday(0))['available_slots']
    assert (slots[0]['time'], slots[-1]['time']) == ('09:00', '16:30')
    assert book(patient_client, doctor, next_weekday(0), '17:00').status_code == 400


def test_patient_cannot_book_two_doctors_at_once(patient_client, doctor):
    day = next_weekday(1)
    first = book(patient_client, doctor, day)
    assert first.status_code == 201
    assert book(patient_client, make_doctor('ravi'), day).status_code == 400
    patient_client.patch(f"/api/appointments/{first.data['appointment']['id']}/cancel/")
    assert book(patient_client, make_doctor('meena'), day).status_code == 201


@pytest.mark.parametrize('value', ['31/12/2000', '2999-01-01'])
def test_bad_birth_date_is_refused_and_nothing_is_saved(patient, patient_client, value):
    response = patient_client.patch('/api/auth/me/', {'full_name': 'Changed', 'date_of_birth': value})
    assert response.status_code == 400
    assert response.data['detail']
    patient.user.refresh_from_db()
    assert patient.user.full_name == 'Pat Kumar'


def test_profile_update_saves_valid_values(patient, patient_client):
    response = patient_client.patch('/api/auth/me/', {
        'full_name': 'New Name', 'date_of_birth': '', 'gender': 'Prefer not to say', 'emergency_name': 'Mum',
    })
    assert response.status_code == 200
    patient.refresh_from_db()
    assert (patient.gender, patient.emergency_contact_name) == ('Prefer not to say', 'Mum')
    assert response.data['full_name'] == 'New Name'


def test_server_start_creates_the_configured_admin(tmp_path):
    """Hosts that skip build.sh must still get the admin account."""
    env = {
        **os.environ, 'DJANGO_SETTINGS_MODULE': 'config.settings.prod', 'SECRET_KEY': 'k7' * 30,
        'DEBUG': 'False', 'DATABASE_URL': f'sqlite:///{(tmp_path / "start.sqlite3").as_posix()}',
        'DEMO_ADMIN_PASSWORD': 'Private#7731', 'PYTHONIOENCODING': 'utf-8',
    }
    code = (
        'import config.wsgi\n'
        'from django.contrib.auth import authenticate\n'
        'assert authenticate(username="admin@mediflow.ai", password="Private#7731").is_superuser\n'
    )
    for _ in range(2):  # A restart must work too.
        result = subprocess.run(
            [sys.executable, '-c', code], cwd=django_settings.BASE_DIR, env=env, capture_output=True, text=True,
        )
        assert result.returncode == 0, result.stderr
