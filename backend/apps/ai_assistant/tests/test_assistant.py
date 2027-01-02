import json
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import patch

import httpx
import pytest
from django.core.cache import cache
from django.utils import timezone
from groq import RateLimitError
from rest_framework.test import APIClient

from apps.ai_assistant.models import Message
from apps.ai_assistant.services.assistant import BUSY_MESSAGE, CARD_READY_MESSAGE, _clean, _language_rule
from apps.ai_assistant.services.assistant_tools import TOOLS_BY_ROLE, _time_ranges, run_tool, tool_schemas
from apps.appointments.models import Appointment
from apps.doctors.models import DoctorProfile
from apps.medical_records.models import Prescription
from apps.patients.models import PatientProfile
from apps.users.models import User

URL = '/api/ai-assistant/assistant/'
HISTORY_URL = '/api/ai-assistant/messages/'

pytestmark = pytest.mark.django_db


def says(text):
    return SimpleNamespace(content=text, tool_calls=None)


def calls(name, **arguments):
    function = SimpleNamespace(name=name, arguments=json.dumps(arguments))
    return SimpleNamespace(content=None, tool_calls=[SimpleNamespace(id='call_1', function=function)])


def rate_limited(retry_after='60'):
    response = httpx.Response(429, headers={'retry-after': retry_after}, request=httpx.Request('POST', 'https://x.test'))
    return RateLimitError('busy', response=response, body=None)


@pytest.fixture(autouse=True)
def setup(settings):
    cache.clear()
    settings.GROQ_API_KEY = 'test-key'


@pytest.fixture
def model():
    """Replaces the AI model. Set `side_effect` to the messages it should return, in order."""
    with patch('apps.ai_assistant.services.assistant.Groq') as groq:
        create = groq.return_value.chat.completions.create

        def script(*steps):
            create.side_effect = [
                step if isinstance(step, Exception) else SimpleNamespace(choices=[SimpleNamespace(message=step)])
                for step in steps
            ]
            return create

        yield script


def make_patient(email, name):
    user = User.objects.create_user(email, 'Zq8#kkkk1', name, 'patient')
    return PatientProfile.objects.create(user=user, date_of_birth='1990-01-01', phone='9999999999', allergies='Penicillin')


def make_doctor(email, name, approved=True):
    user = User.objects.create_user(email, 'Zq8#kkkk1', name, 'doctor')
    return DoctorProfile.objects.create(
        user=user, specialization='Cardiologist', qualification='MD', is_approved=approved
    )


@pytest.fixture
def patient():
    return make_patient('p1@x.test', 'Asha Rao')


@pytest.fixture
def other_patient():
    return make_patient('p2@x.test', 'Ravi Jain')


@pytest.fixture
def doctor():
    return make_doctor('d1@x.test', 'Dr. Meera Iyer')


@pytest.fixture
def admin():
    return User.objects.create_user('a@x.test', 'Zq8#kkkk1', 'Admin', 'admin')


def next_monday():
    today = timezone.localdate()
    return today + timedelta(days=7 - today.weekday())


def book(patient, doctor, at='10:00', status='SCHEDULED'):
    return Appointment.objects.create(
        patient=patient, doctor=doctor, appointment_date=next_monday(), appointment_time=at, status=status, reason='Checkup'
    )


def ask(user, text='Hello'):
    client = APIClient()
    client.force_authenticate(user)
    return client.post(URL, {'message': text}, format='json')


# ── Access ───────────────────────────────────────────────────

def test_login_and_approval_are_required():
    assert APIClient().post(URL, {'message': 'hi'}, format='json').status_code == 401
    assert ask(make_doctor('new@x.test', 'New', approved=False).user).status_code == 403


def test_each_role_is_offered_only_its_own_tools(patient, doctor, admin, model):
    for user in (patient.user, doctor.user, admin):
        create = model(says('Hi'))
        assert ask(user).status_code == 200
        offered = {tool['function']['name'] for tool in create.call_args.kwargs['tools']}
        assert offered == set(TOOLS_BY_ROLE[user.role])


def test_tools_of_another_role_are_refused(patient, doctor):
    assert 'error' in run_tool(patient.user, 'hospital_stats', {}, [])
    assert 'error' in run_tool(patient.user, 'find_patients', {}, [])
    assert 'error' in run_tool(doctor.user, 'prepare_doctor_approval', {'doctor_id': doctor.id}, [])


def test_every_lookup_without_arguments_works(patient, doctor, admin):
    Prescription.objects.create(
        appointment=book(patient, doctor, status='COMPLETED'), patient=patient, doctor=doctor,
        symptoms='Cough', prescription_text='Rest'
    )
    for user in (patient.user, doctor.user, admin):
        for tool in tool_schemas(user.role):
            name, required = tool['function']['name'], tool['function']['parameters']['required']
            if not required and not name.startswith('prepare_'):
                result = run_tool(user, name, {}, [])
                assert 'error' not in result, name
                json.dumps(result)


# ── Privacy ──────────────────────────────────────────────────

def test_patient_cannot_reach_another_patients_appointment(patient, other_patient, doctor):
    appointment = book(other_patient, doctor)
    actions = []
    assert 'error' in run_tool(patient.user, 'prepare_cancellation', {'appointment_id': appointment.id}, actions)
    assert actions == []
    assert run_tool(patient.user, 'my_appointments', {'period': 'upcoming'}, [])['total'] == 0


def test_doctor_sees_history_of_own_patients_only(patient, other_patient, doctor):
    book(patient, doctor)
    assert run_tool(doctor.user, 'patient_history', {'patient_id': patient.id}, [])['allergies'] == 'Penicillin'
    assert 'error' in run_tool(doctor.user, 'patient_history', {'patient_id': other_patient.id}, [])


def test_extra_arguments_from_the_model_are_ignored(patient, other_patient, doctor):
    book(other_patient, doctor)
    result = run_tool(patient.user, 'my_appointments', {'period': 'upcoming', 'patient_id': other_patient.id}, [])
    assert result['total'] == 0


# ── Cards ────────────────────────────────────────────────────

def test_booking_card_changes_nothing_and_its_params_book(patient, doctor, model):
    day = str(next_monday())
    model(
        calls('prepare_booking', doctor_id=doctor.id, date=day, time='11:00', reason='Checkup'),
        says('Please press Confirm.'),
    )
    response = ask(patient.user, 'Book Monday 11')
    action = response.data['actions'][0]
    assert action['type'] == 'book_appointment'
    assert Appointment.objects.count() == 0

    client = APIClient()
    client.force_authenticate(patient.user)
    assert client.post('/api/appointments/', action['params'], format='json').status_code == 201
    assert Appointment.objects.get().patient == patient


def test_taken_time_gives_no_card(patient, other_patient, doctor):
    book(other_patient, doctor, at='11:00')
    actions = []
    result = run_tool(
        patient.user, 'prepare_booking', {'doctor_id': doctor.id, 'date': str(next_monday()), 'time': '11:00'}, actions
    )
    assert 'error' in result and actions == []


@pytest.mark.parametrize('arguments', [
    {}, {'doctor_id': 'abc', 'date': '2030-01-01', 'time': '10:00'},
    {'doctor_id': 1, 'date': 'Monday', 'time': '10:00'}, {'doctor_id': 1, 'date': '2030-01-01', 'time': 'noon'},
])
def test_bad_arguments_are_explained_not_raised(patient, arguments):
    assert 'error' in run_tool(patient.user, 'prepare_booking', arguments, [])


def test_cancel_and_approve_cards_work_through_the_normal_endpoints(patient, doctor, admin):
    appointment = book(patient, doctor)
    pending = make_doctor('new@x.test', 'New Doctor', approved=False)
    actions = []
    run_tool(doctor.user, 'prepare_cancellation', {'appointment_id': appointment.id}, actions)
    run_tool(admin, 'prepare_doctor_approval', {'doctor_id': pending.id}, actions)
    appointment.refresh_from_db()
    pending.refresh_from_db()
    assert appointment.status == 'SCHEDULED' and not pending.is_approved

    client = APIClient()
    client.force_authenticate(doctor.user)
    assert client.patch(f"/api/appointments/{actions[0]['params']['appointment_id']}/cancel/").status_code == 200
    client.force_authenticate(admin)
    assert client.patch(f"/api/doctors/{actions[1]['params']['doctor_id']}/approve/").status_code == 200
    appointment.refresh_from_db()
    pending.refresh_from_db()
    assert appointment.status == 'CANCELLED' and pending.is_approved


# ── Replies ──────────────────────────────────────────────────

@pytest.mark.parametrize('text', ['I have chest pain', 'mujhe seene mein dard ho raha hai'])
def test_patient_emergency_is_answered_without_the_model(patient, model, text):
    create = model()
    response = ask(patient.user, text)
    assert response.data['emergency'] is True
    assert '112' in response.data['reply']
    create.assert_not_called()


def test_fallback_model_answers_when_the_main_one_is_busy(patient, model, settings):
    create = model(rate_limited(), says('Hello'))
    assert ask(patient.user).data['reply'] == 'Hello'
    assert [c.kwargs['model'] for c in create.call_args_list] == [settings.GROQ_MODEL, settings.GROQ_FALLBACK_MODEL]


def test_short_rate_limit_is_waited_out(patient, model):
    model(rate_limited(), rate_limited('2'), says('Hello'))
    with patch('apps.ai_assistant.services.assistant.time.sleep') as sleep:
        assert ask(patient.user).data['reply'] == 'Hello'
    sleep.assert_called_once()


def test_busy_reply_is_shown_but_not_saved(patient, model):
    model(rate_limited(), rate_limited())
    assert ask(patient.user).data['reply'] == BUSY_MESSAGE
    assert Message.objects.count() == 0


def test_ready_card_is_kept_when_the_closing_sentence_fails(patient, doctor, model):
    appointment = book(patient, doctor)
    model(calls('prepare_cancellation', appointment_id=appointment.id), rate_limited(), rate_limited())
    response = ask(patient.user, 'cancel it')
    assert response.data['reply'] == CARD_READY_MESSAGE
    assert len(response.data['actions']) == 1


def test_missing_key_gives_a_clear_reply(patient, settings):
    settings.GROQ_API_KEY = ''
    response = ask(patient.user)
    assert response.status_code == 200 and response.data['reply']


def test_times_are_grouped_and_ids_are_hidden():
    assert _time_ranges(['09:00', '09:30', '10:00', '12:00']) == ['09:00 to 10:00', '12:00']
    assert _time_ranges([]) == []
    assert _clean('**Asha Rao** (patient_id 2), 10 AM') == 'Asha Rao, 10 AM'


@pytest.mark.parametrize('text, expected', [
    ('Monday wali appointment cancel kar do', 'in Hinglish'),
    ('मेरी अपॉइंटमेंट कब है?', 'in Hindi'),
    ('Show my bills', ''),
])
def test_reply_language_follows_the_message(text, expected):
    rule = _language_rule(text)
    assert expected in rule if expected else rule == ''


# ── History ──────────────────────────────────────────────────

def test_history_is_private_and_can_be_cleared(patient, other_patient, admin, model):
    for user in (patient.user, other_patient.user, admin):
        model(says('Hi'))
        ask(user)
    client = APIClient()
    client.force_authenticate(patient.user)
    assert len(client.get(HISTORY_URL).data) == 2
    assert client.delete(HISTORY_URL).status_code == 204
    assert client.get(HISTORY_URL).data == []
    assert Message.objects.filter(user=other_patient.user).count() == 2
    assert Message.objects.filter(user=admin).count() == 2
