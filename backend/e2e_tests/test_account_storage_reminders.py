"""Uploads kept in the database, reminders that run by themselves, and settings that really apply."""
from datetime import datetime, timedelta
from unittest.mock import patch

import pytest
from django.core import mail
from django.core.cache import cache
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from rest_framework.test import APIClient

from apps.appointments.models import Appointment
from apps.departments.models import HospitalSettings
from apps.doctors.models import DoctorProfile
from apps.medical_records import serializers as report_serializers
from apps.medical_records.models import MedicalReport
from apps.notifications import tasks
from apps.notifications.models import Notification
from apps.patients.models import PatientProfile
from apps.storage.models import StoredFile
from apps.users.models import User

pytestmark = pytest.mark.django_db
DAILY = '/api/notifications/daily-reminders/'
ME = '/api/auth/me/'
HOSPITAL = '/api/departments/hospital-settings/'


@pytest.fixture(autouse=True)
def clean(settings):
    cache.clear()
    settings.BREVO_API_KEY = ''
    mail.outbox = []


@pytest.fixture
def patient():
    user = User.objects.create_user('p@x.test', 'Zq8#kkkk1', 'Asha Rao', 'patient')
    return PatientProfile.objects.create(user=user, phone='9999999999')


@pytest.fixture
def doctor():
    user = User.objects.create_user('d@x.test', 'Zq8#kkkk1', 'Meera Iyer', 'doctor')
    return DoctorProfile.objects.create(user=user, specialization='Cardiology', qualification='MD', is_approved=True)


@pytest.fixture
def admin():
    return User.objects.create_user('a@x.test', 'Zq8#kkkk1', 'Admin', 'admin')


def client_for(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


def upload(patient, data=b'report bytes', name='blood.pdf'):
    return client_for(patient.user).post(
        '/api/medical-records/reports/', {'title': 'Blood', 'file': SimpleUploadedFile(name, data)}, format='multipart'
    )


def tomorrow_appointment(patient, doctor, at='10:00'):
    appointment = Appointment.objects.create(
        patient=patient, doctor=doctor, appointment_date=timezone.localdate() + timedelta(days=1), appointment_time=at
    )
    # Forget the booking messages that creating an appointment sends.
    mail.outbox.clear()
    Notification.objects.all().delete()
    return appointment


def at_hour(hour):
    """Runs the code as if it were this hour today."""
    now = timezone.make_aware(datetime.combine(timezone.localdate(), datetime.min.time())) + timedelta(hours=hour)
    return patch('django.utils.timezone.now', return_value=now)


# ── Uploads ──────────────────────────────────────────────────

def test_report_is_in_the_database_not_on_disk(patient, settings):
    assert upload(patient).status_code == 201
    report = MedicalReport.objects.get()
    assert bytes(StoredFile.objects.get(name=report.file.name).content) == b'report bytes'
    assert not (settings.MEDIA_ROOT / report.file.name).exists()
    response = client_for(patient.user).get(f'/api/medical-records/reports/{report.id}/download/')
    assert response.status_code == 200
    assert b''.join(response.streaming_content) == b'report bytes'


def test_same_name_does_not_overwrite(patient):
    upload(patient, b'one')
    upload(patient, b'two')
    contents = {r.file.open('rb').read() for r in MedicalReport.objects.all()}
    assert contents == {b'one', b'two'}


def test_deleting_a_report_removes_its_file(patient):
    upload(patient)
    MedicalReport.objects.get().delete()
    assert StoredFile.objects.count() == 0


def test_lost_file_is_explained(patient):
    upload(patient)
    StoredFile.objects.all().delete()
    response = client_for(patient.user).get(f'/api/medical-records/reports/{MedicalReport.objects.get().id}/download/')
    assert response.status_code == 404 and 'upload the report again' in response.data['detail']


def test_patient_storage_limit(patient, monkeypatch):
    monkeypatch.setattr(report_serializers, 'MAX_TOTAL_SIZE_PER_PATIENT', 15)
    assert upload(patient, b'0123456789').status_code == 201
    assert upload(patient, b'0123456789').status_code == 400


def test_files_saved_on_disk_earlier_still_open(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    (tmp_path / 'old.txt').write_bytes(b'old')
    assert default_storage.open('old.txt').read() == b'old'


# ── Reminders ────────────────────────────────────────────────

def test_daily_reminders_send_once(patient, doctor):
    tomorrow_appointment(patient, doctor)
    with at_hour(10):
        assert APIClient().post(DAILY).data == {'finished': True}
        assert len(mail.outbox) == 2
        APIClient().post(DAILY)
    assert len(mail.outbox) == 2
    assert Notification.objects.filter(notification_type='APPOINTMENT_REMINDER').count() == 1
    assert tasks.send_appointment_reminders() == 0


def test_no_reminders_at_night(patient, doctor):
    tomorrow_appointment(patient, doctor)
    with at_hour(3):
        assert APIClient().post(DAILY).data == {'finished': False}
    assert mail.outbox == []


def test_time_limit_leaves_the_rest_for_the_next_run(patient, doctor):
    tomorrow_appointment(patient, doctor)
    assert tasks.send_appointment_reminders(time_limit=-1) == 0
    assert tasks.send_appointment_reminders() == 1


def test_one_failing_reminder_does_not_stop_the_others(patient, doctor):
    tomorrow_appointment(patient, doctor)
    tomorrow_appointment(patient, doctor, '11:00')
    with patch.object(tasks, '_send_reminder', side_effect=[RuntimeError, None]):
        assert tasks.send_appointment_reminders() == 1


# ── Account settings ─────────────────────────────────────────

def test_settings_are_saved_in_the_account(patient, doctor, admin):
    for user, changes in (
        (patient.user, {'email_reminders': False, 'preferred_language': 'Hindi'}),
        (doctor.user, {'show_assistant': False, 'phone': '98'}),
        (admin, {'email_feedback': False, 'title': 'Lead'}),
    ):
        assert client_for(user).patch(ME, {'preferences': changes}, format='json').status_code == 200
        saved = client_for(User.objects.get(pk=user.pk)).get(ME).data['preferences']
        assert {key: saved[key] for key in changes} == changes


@pytest.mark.parametrize('bad', ['text', {'role': 'admin'}, {'email_reminders': 'maybe'}, {'show_assistant': True}])
def test_bad_settings_are_refused(patient, bad):
    assert client_for(patient.user).patch(ME, {'preferences': bad}, format='json').status_code == 400


def test_reminder_email_switch(patient, doctor):
    patient.user.preferences = {'email_reminders': False}
    patient.user.save()
    tomorrow_appointment(patient, doctor)
    tasks.send_appointment_reminders()
    assert [m.to for m in mail.outbox] == [['d@x.test']]
    assert Notification.objects.filter(user=patient.user).count() == 1


def test_doctor_booking_switch_keeps_the_patient_email(patient, doctor):
    doctor.user.preferences = {'email_bookings': False}
    doctor.user.save()
    tasks.send_appointment_booked_notification(tomorrow_appointment(patient, doctor).id)
    assert [m.to for m in mail.outbox] == [['p@x.test']]
    assert Notification.objects.filter(user=doctor.user).count() == 1


def test_photo(patient):
    client = client_for(patient.user)
    photo = 'data:image/jpeg;base64,/9j/4AAQ'
    assert client.patch(ME, {'photo': photo}, format='json').data['photo'] == photo
    for bad in ('javascript:alert(1)', 'data:text/html;base64,AAAA', 'data:image/svg+xml;base64,AAAA',
                'data:image/png;base64,' + 'A' * 200_000):
        assert client.patch(ME, {'photo': bad}, format='json').status_code == 400
    assert client.patch(ME, {'photo': ''}, format='json').data['photo'] == ''


# ── Hospital details ─────────────────────────────────────────

def test_only_admin_edits_hospital_details(patient, doctor, admin):
    for user in (patient.user, doctor.user):
        assert client_for(user).get(HOSPITAL).status_code == 403
        assert client_for(user).patch(HOSPITAL, {'name': 'X'}, format='json').status_code == 403
    assert client_for(admin).patch(HOSPITAL, {'reception_phone': '011-5550100'}, format='json').status_code == 200
    assert HospitalSettings.load().reception_phone == '011-5550100'


def test_emails_show_only_real_contact_details(patient, doctor):
    def booked_email():
        mail.outbox = []
        tasks.send_appointment_booked_notification(tomorrow_appointment(patient, doctor).id)
        Appointment.objects.all().delete()
        message = mail.outbox[0]
        return message.body + message.alternatives[0][0]

    text = booked_email()
    assert '112' in text
    for fake in ('2345-6789', 'support@mediflow.ai', 'Reception'):
        assert fake not in text

    hospital = HospitalSettings.load()
    hospital.reception_phone, hospital.address = '011-5550100', '<b>Road</b>'
    hospital.save()
    text = booked_email()
    assert 'Reception: 011-5550100' in text and '&lt;b&gt;Road' in text
