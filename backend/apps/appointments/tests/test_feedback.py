import pytest
from django.core import mail
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from apps.users.models import User
from apps.patients.models import PatientProfile
from apps.doctors.models import DoctorProfile
from apps.departments.models import Department
from apps.appointments.models import Appointment, AppointmentFeedback
from apps.notifications.models import Notification


@pytest.mark.django_db
def test_full_post_consultation_feedback_and_rating_flow():
    dept, _ = Department.objects.get_or_create(
        name='Cardiology',
        defaults={'description': 'Heart care'}
    )
    doc_user = User.objects.create_user(
        email='fb_doc@example.com',
        password='Password123!',
        full_name='Dr. Rajesh Sharma',
        role='doctor'
    )
    doctor = DoctorProfile.objects.create(
        user=doc_user,
        specialization='Cardiologist',
        experience_years=10,
        qualification='MBBS, MD',
        department=dept,
        is_approved=True
    )

    pat_user = User.objects.create_user(
        email='fb_pat@example.com',
        password='Password123!',
        full_name='Aarav Singh',
        role='patient'
    )
    patient = PatientProfile.objects.create(user=pat_user, phone='9999999999')

    other_pat_user = User.objects.create_user(
        email='fb_other@example.com',
        password='Password123!',
        full_name='Other Patient',
        role='patient'
    )
    PatientProfile.objects.create(user=other_pat_user, phone='8888888888')

    admin_user = User.objects.create_user(
        email='fb_admin@example.com',
        password='Password123!',
        full_name='Hospital Admin',
        role='admin'
    )

    today = timezone.localtime().date()
    appt = Appointment.objects.create(
        patient=patient,
        doctor=doctor,
        appointment_date=today,
        appointment_time='10:00',
        status='SCHEDULED',
        reason='Chest checkup'
    )

    pat_client = APIClient()
    pat_client.force_authenticate(user=pat_user)
    other_client = APIClient()
    other_client.force_authenticate(user=other_pat_user)
    doc_client = APIClient()
    doc_client.force_authenticate(user=doc_user)
    admin_client = APIClient()
    admin_client.force_authenticate(user=admin_user)

    # 1. Cannot submit feedback while appointment is still SCHEDULED
    res_early = pat_client.post(f'/api/appointments/{appt.id}/feedback/', {'rating': 5, 'comment': 'Too early'})
    assert res_early.status_code == status.HTTP_400_BAD_REQUEST

    # 2. Doctor completes consultation -> triggers FEEDBACK_REQUEST notification & email to Patient
    mail.outbox = []
    res_consult = doc_client.post('/api/medical-records/consultations/', {
        'appointment_id': appt.id,
        'symptoms': 'Mild palpitations',
        'observations': 'ECG normal',
        'prescription_text': 'Rest and hydrate'
    }, format='json')
    assert res_consult.status_code == status.HTTP_201_CREATED
    appt.refresh_from_db()
    assert appt.status == 'COMPLETED'

    req_notif = Notification.objects.filter(user=pat_user, notification_type='FEEDBACK_REQUEST').first()
    assert req_notif is not None
    assert any(pat_user.email in m.to for m in mail.outbox)

    # 3. Other patient cannot rate someone else's appointment
    res_forbid = other_client.post(f'/api/appointments/{appt.id}/feedback/', {'rating': 1, 'comment': 'Fake'})
    assert res_forbid.status_code == status.HTTP_403_FORBIDDEN

    # 4. Patient submits genuine 5-star feedback -> notifies Doctor & Admin
    mail.outbox = []
    res_fb = pat_client.post(f'/api/appointments/{appt.id}/feedback/', {
        'rating': 5,
        'comment': 'Dr. Sharma explained every report very calmly!'
    }, format='json')
    assert res_fb.status_code == status.HTTP_201_CREATED
    fb_id = res_fb.data['feedback']['id']

    # Duplicate submission blocked
    res_dup = pat_client.post(f'/api/appointments/{appt.id}/feedback/', {'rating': 4}, format='json')
    assert res_dup.status_code == status.HTTP_400_BAD_REQUEST

    assert Notification.objects.filter(user=doc_user, notification_type='FEEDBACK_SUBMITTED').exists()
    assert Notification.objects.filter(user=admin_user, notification_type='FEEDBACK_SUBMITTED').exists()
    assert any(admin_user.email in m.to for m in mail.outbox)

    # 5. Doctor listing exposes real average_rating & review_count
    res_docs = pat_client.get('/api/doctors/')
    assert res_docs.status_code == status.HTTP_200_OK
    doc_payload = next(d for d in res_docs.data if d['id'] == doctor.id)
    assert doc_payload['average_rating'] == 5.0
    assert doc_payload['review_count'] == 1

    # 6. Admin & Doctor list endpoints return real summary and results
    res_admin_list = admin_client.get('/api/appointments/feedback/')
    assert res_admin_list.status_code == status.HTTP_200_OK
    assert res_admin_list.data['summary']['total_reviews'] == 1
    assert res_admin_list.data['summary']['average_rating'] == 5.0
    assert res_admin_list.data['summary']['satisfaction_rate'] == 100
    assert res_admin_list.data['summary']['open_grievances'] == 1

    # 7. Admin responds & resolves feedback -> notifies patient
    res_respond = admin_client.patch(f'/api/appointments/feedback/{fb_id}/respond/', {
        'admin_note': 'Thank you for sharing your kind review!',
        'status': 'RESOLVED'
    }, format='json')
    assert res_respond.status_code == status.HTTP_200_OK
    assert res_respond.data['feedback']['status'] == 'RESOLVED'
    assert Notification.objects.filter(user=pat_user, notification_type='FEEDBACK_RESOLVED').exists()
