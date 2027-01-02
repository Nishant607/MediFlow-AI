"""
What the chatbot can look up and prepare, per role.

Every tool is limited to what the signed-in user may already see. Tools never change data:
the prepare_* tools only return an action card. When the user presses Confirm, the frontend
calls the normal API endpoint, which checks permissions and validity again.
"""
import logging
from datetime import date, datetime, timedelta

from django.db.models import Avg, Count, Q, Sum
from django.utils import timezone

from apps.ai_assistant.services.retrieval import get_relevant_chunks
from apps.appointments.constants import SLOT_DURATION_MINUTES
from apps.appointments.models import Appointment, AppointmentFeedback
from apps.appointments.services import get_available_slots, is_slot_bookable
from apps.billing.models import Invoice, InvoiceItem
from apps.departments.models import HospitalSettings
from apps.doctors.models import DoctorProfile
from apps.doctors.names import bare_doctor_name
from apps.medical_records.models import Prescription
from apps.medical_records.permissions import user_can_access_patient_records
from apps.patients.models import PatientProfile

logger = logging.getLogger(__name__)

MAX_ROWS = 15


class ToolError(Exception):
    """A problem the assistant should explain to the user."""


def _doctor_name(doctor):
    return f"Dr. {bare_doctor_name(doctor.user.full_name)}"


def _parse_date(value, default=None):
    if not value:
        return default
    try:
        return date.fromisoformat(str(value))
    except ValueError:
        raise ToolError('Dates must look like YYYY-MM-DD.')


def _parse_time(value):
    try:
        return datetime.strptime(str(value).strip()[:5], '%H:%M').time()
    except ValueError:
        raise ToolError('Times must look like HH:MM in 24-hour format.')


def _when(day, at):
    return f"{day.strftime('%a, %d %b %Y')} at {at.strftime('%I:%M %p')}"


def _appointment_row(appointment, show):
    row = {
        'appointment_id': appointment.id,
        'date': str(appointment.appointment_date),
        'time': appointment.appointment_time.strftime('%I:%M %p'),
        'status': appointment.status,
        'reason': appointment.reason,
    }
    if 'doctor' in show:
        row['doctor'] = _doctor_name(appointment.doctor)
    if 'patient' in show:
        row['patient'] = appointment.patient.user.full_name
        row['patient_id'] = appointment.patient_id
    return row


def _limited(queryset, to_row):
    """Returns at most MAX_ROWS rows and says how many exist, so the model cannot miscount."""
    return {'total': queryset.count(), 'rows': [to_row(item) for item in queryset[:MAX_ROWS]]}


# ── Shared ───────────────────────────────────────────────────

def hospital_info(user, actions, query):
    chunks = get_relevant_chunks(str(query))
    hospital = HospitalSettings.load()
    contact = {
        'name': hospital.name, 'emergency': hospital.emergency_phone, 'reception': hospital.reception_phone,
        'email': hospital.support_email, 'address': hospital.address, 'hours': hospital.operating_hours,
    }
    result = {
        'documents': [chunk[:1000] for chunk in chunks],
        'hospital_contact': {key: value for key, value in contact.items() if value},
    }
    return result if chunks else {**result, 'note': 'No document found.'}


def find_doctors(user, actions, search=''):
    doctors = DoctorProfile.objects.filter(is_approved=True).select_related('user', 'department').annotate(
        rating=Avg('feedbacks__rating')
    ).order_by('id')
    words = [w for w in str(search or '').replace('.', ' ').split() if w.lower() not in ('dr', 'doctor')]
    for word in words:
        doctors = doctors.filter(
            Q(user__full_name__icontains=word) | Q(specialization__icontains=word) | Q(department__name__icontains=word)
        )
    result = _limited(doctors, lambda d: {
        'doctor_id': d.id,
        'name': _doctor_name(d),
        'specialization': d.specialization,
        'department': d.department.name if d.department else None,
        'experience_years': d.experience_years,
        'working_hours': d.available_time,
        'rating': round(float(d.rating), 1) if d.rating is not None else None,
    })
    if words and not result['total']:
        result['note'] = 'No match. Call again with an empty search to see every doctor.'
    return result


def prepare_cancellation(user, actions, appointment_id):
    appointments = Appointment.objects.select_related('doctor__user', 'patient__user')
    if user.role == 'patient':
        appointments = appointments.filter(patient=user.patient_profile)
    elif user.role == 'doctor':
        appointments = appointments.filter(doctor=user.doctor_profile)
    appointment = appointments.filter(pk=appointment_id).first()
    if appointment is None:
        raise ToolError('Appointment not found.')
    if appointment.status != 'SCHEDULED':
        raise ToolError(f'This appointment is already {appointment.status.lower()}.')
    details = [['When', _when(appointment.appointment_date, appointment.appointment_time)]]
    if user.role != 'doctor':
        details.insert(0, ['Doctor', _doctor_name(appointment.doctor)])
    if user.role != 'patient':
        details.insert(0, ['Patient', appointment.patient.user.full_name])
    return _prepare(actions, 'cancel_appointment', 'Cancel this appointment?', details, {
        'appointment_id': appointment.id,
    })


def _prepare(actions, kind, title, details, params):
    action = {'type': kind, 'title': title, 'details': details, 'params': params}
    if action not in actions:
        actions.append(action)
    return {'status': 'NOT DONE YET. A card with a Confirm button is shown to the user. Ask them to press Confirm.'}


# ── Patient ──────────────────────────────────────────────────

def _time_ranges(times):
    """['09:00', '09:30', '10:00', '12:00'] -> ['09:00 to 10:00', '12:00']"""
    groups = []
    for value in times:
        minutes = int(value[:2]) * 60 + int(value[3:])
        if groups and minutes - groups[-1][2] == SLOT_DURATION_MINUTES:
            groups[-1][1:] = [value, minutes]
        else:
            groups.append([value, value, minutes])
    return [first if first == last else f'{first} to {last}' for first, last, _ in groups]


def available_slots(user, actions, doctor_id, date):
    doctor = DoctorProfile.objects.select_related('user').filter(pk=doctor_id, is_approved=True).first()
    if doctor is None:
        raise ToolError('Doctor not found. Use find_doctors to get the doctor_id.')
    day = _parse_date(date)
    if day is None:
        raise ToolError('A date is needed.')
    result = get_available_slots(doctor, day)
    free = [slot['time'] for slot in result['available_slots'] if slot['available']]
    return {
        'doctor': _doctor_name(doctor), 'date': str(day), 'weekday': day.strftime('%A'), 'free_start_times': _time_ranges(free),
        'note': result['message'] or (
            f'Every {SLOT_DURATION_MINUTES} minutes, both ends included.' if free else 'No free times left on this date.'
        ),
    }


def prepare_booking(user, actions, doctor_id, date, time, reason=''):
    doctor = DoctorProfile.objects.select_related('user').filter(pk=doctor_id, is_approved=True).first()
    if doctor is None:
        raise ToolError('Doctor not found. Use find_doctors to get the doctor_id.')
    day, at = _parse_date(date), _parse_time(time)
    if day is None:
        raise ToolError('A date is needed.')
    bookable, problem = is_slot_bookable(doctor, day, at)
    if not bookable:
        raise ToolError(problem)
    if Appointment.objects.filter(
        patient=user.patient_profile, appointment_date=day, appointment_time=at, status='SCHEDULED'
    ).exists():
        raise ToolError('The patient already has an appointment at this date and time.')
    reason = str(reason or '').strip()[:255]
    details = [['Doctor', f'{_doctor_name(doctor)} ({doctor.specialization})'], ['When', _when(day, at)]]
    if reason:
        details.append(['Reason', reason])
    return _prepare(actions, 'book_appointment', 'Book this appointment?', details, {
        'doctor_id': doctor.id, 'appointment_date': str(day),
        'appointment_time': at.strftime('%H:%M'), 'reason': reason,
    })


def my_appointments(user, actions, period='upcoming'):
    appointments = Appointment.objects.filter(patient=user.patient_profile).select_related('doctor__user')
    today = timezone.localdate()
    if period == 'upcoming':
        appointments = appointments.filter(
            status='SCHEDULED', appointment_date__gte=today
        ).order_by('appointment_date', 'appointment_time')
    else:
        appointments = appointments.filter(
            Q(appointment_date__lt=today) | ~Q(status='SCHEDULED')
        ).order_by('-appointment_date', '-appointment_time')
    return _limited(appointments, lambda a: _appointment_row(a, ('doctor',)))


def _invoice_row(invoice):
    return {
        'invoice': f'INV-{invoice.id:05d}',
        'visit_date': str(invoice.appointment.appointment_date),
        'doctor': _doctor_name(invoice.appointment.doctor),
        'amount_rs': str(sum(item.amount for item in invoice.items.all())),
        'status': invoice.status,
    }


def my_bills(user, actions):
    invoices = Invoice.objects.filter(patient=user.patient_profile)
    unpaid = InvoiceItem.objects.filter(invoice__in=invoices, invoice__status='PENDING').aggregate(t=Sum('amount'))['t']
    rows = invoices.select_related('appointment__doctor__user').prefetch_related('items').order_by('-created_at')
    return {**_limited(rows, _invoice_row), 'total_unpaid_rs': str(unpaid or 0)}


def _prescription_row(prescription):
    return {
        'date': str(prescription.appointment.appointment_date),
        'doctor': _doctor_name(prescription.doctor),
        'symptoms': prescription.symptoms[:300],
        'observations': prescription.observations[:300],
        'prescription': prescription.prescription_text[:500],
    }


def my_prescriptions(user, actions):
    rows = Prescription.objects.filter(patient=user.patient_profile).select_related('appointment', 'doctor__user')
    return _limited(rows.order_by('-created_at'), _prescription_row)


# ── Doctor ───────────────────────────────────────────────────

def my_schedule(user, actions, date_from=None, date_to=None):
    start = _parse_date(date_from, timezone.localdate())
    end = _parse_date(date_to, start)
    appointments = Appointment.objects.filter(
        doctor=user.doctor_profile, appointment_date__range=(start, end)
    ).exclude(status='CANCELLED').select_related('patient__user').order_by('appointment_date', 'appointment_time')
    return {'from': str(start), 'to': str(end), **_limited(appointments, lambda a: _appointment_row(a, ('patient',)))}


def my_patients(user, actions, search=''):
    patients = PatientProfile.objects.filter(
        appointments__doctor=user.doctor_profile, user__full_name__icontains=str(search or '').strip()
    ).select_related('user').distinct().order_by('user__full_name')
    return _limited(patients, lambda p: {'patient_id': p.id, 'name': p.user.full_name, 'gender': p.gender})


def patient_history(user, actions, patient_id):
    patient = PatientProfile.objects.select_related('user').filter(pk=patient_id).first()
    if patient is None or not user_can_access_patient_records(user, patient):
        raise ToolError('This is not one of your patients.')
    rows = Prescription.objects.filter(patient=patient).select_related('appointment', 'doctor__user')
    return {
        'patient': patient.user.full_name,
        'date_of_birth': str(patient.date_of_birth or 'not recorded'),
        'blood_group': patient.blood_group or 'not recorded',
        'allergies': patient.allergies or 'not recorded',
        'chronic_conditions': patient.chronic_conditions or 'not recorded',
        'visits': _limited(rows.order_by('-created_at'), _prescription_row),
    }


def _feedback(feedback):
    summary = feedback.aggregate(average=Avg('rating'), total=Count('id'))
    return {
        'average_rating': round(float(summary['average']), 1) if summary['average'] is not None else None,
        **_limited(feedback.select_related('patient__user', 'doctor__user').order_by('-created_at'), lambda f: {
            'rating': f.rating, 'comment': f.comment[:300], 'patient': f.patient.user.full_name,
            'doctor': _doctor_name(f.doctor), 'status': f.status,
        }),
    }


def my_reviews(user, actions):
    return _feedback(AppointmentFeedback.objects.filter(doctor=user.doctor_profile))


# ── Admin ────────────────────────────────────────────────────

def hospital_stats(user, actions):
    today = timezone.localdate()
    amounts = InvoiceItem.objects
    return {
        'patients': PatientProfile.objects.count(),
        'approved_doctors': DoctorProfile.objects.filter(is_approved=True).count(),
        'doctors_waiting_for_approval': DoctorProfile.objects.filter(is_approved=False).count(),
        'appointments_total': Appointment.objects.count(),
        'appointments_scheduled_today': Appointment.objects.filter(appointment_date=today, status='SCHEDULED').count(),
        'revenue_paid_rs': str(amounts.filter(invoice__status='PAID').aggregate(t=Sum('amount'))['t'] or 0),
        'unpaid_rs': str(amounts.filter(invoice__status='PENDING').aggregate(t=Sum('amount'))['t'] or 0),
        'unpaid_bills': Invoice.objects.filter(status='PENDING').count(),
    }


def list_appointments(user, actions, date_from=None, date_to=None, status=None):
    start = _parse_date(date_from, timezone.localdate())
    end = _parse_date(date_to, start)
    appointments = Appointment.objects.filter(appointment_date__range=(start, end))
    if status:
        appointments = appointments.filter(status=str(status).upper())
    appointments = appointments.select_related('patient__user', 'doctor__user').order_by(
        'appointment_date', 'appointment_time'
    )
    return {
        'from': str(start), 'to': str(end),
        **_limited(appointments, lambda a: _appointment_row(a, ('doctor', 'patient'))),
    }


def find_patients(user, actions, search=''):
    search = str(search or '').strip()
    patients = PatientProfile.objects.filter(
        Q(user__full_name__icontains=search) | Q(user__email__icontains=search) | Q(phone__icontains=search)
    ).select_related('user').annotate(visits=Count('appointments')).order_by('-user__created_at')
    return _limited(patients, lambda p: {
        'name': p.user.full_name, 'email': p.user.email, 'phone': p.phone,
        'appointments': p.visits, 'joined': str(timezone.localtime(p.user.created_at).date()),
    })


def pending_doctors(user, actions):
    doctors = DoctorProfile.objects.filter(is_approved=False).select_related('user', 'department').order_by('id')
    return _limited(doctors, lambda d: {
        'doctor_id': d.id, 'name': _doctor_name(d), 'email': d.user.email, 'specialization': d.specialization,
        'qualification': d.qualification, 'experience_years': d.experience_years,
    })


def unpaid_bills(user, actions):
    invoices = Invoice.objects.filter(status='PENDING').select_related(
        'appointment__doctor__user', 'patient__user'
    ).prefetch_related('items').order_by('created_at')
    return _limited(invoices, lambda i: {**_invoice_row(i), 'patient': i.patient.user.full_name})


def patient_feedback(user, actions, only_critical=False):
    feedback = AppointmentFeedback.objects.all()
    if only_critical:
        feedback = feedback.filter(rating__lte=2)
    return _feedback(feedback)


def prepare_doctor_approval(user, actions, doctor_id):
    doctor = DoctorProfile.objects.select_related('user').filter(pk=doctor_id).first()
    if doctor is None:
        raise ToolError('Doctor not found. Use pending_doctors to get the doctor_id.')
    if doctor.is_approved:
        raise ToolError('This doctor is already approved.')
    return _prepare(actions, 'approve_doctor', 'Approve this doctor?', [
        ['Doctor', _doctor_name(doctor)], ['Specialization', doctor.specialization],
        ['Qualification', doctor.qualification], ['Email', doctor.user.email],
    ], {'doctor_id': doctor.id})


def prepare_reminders(user, actions):
    tomorrow = timezone.localdate() + timedelta(days=1)
    count = Appointment.objects.filter(
        appointment_date=tomorrow, status='SCHEDULED', reminder_sent_at=None
    ).count()
    if not count:
        raise ToolError('Nobody is left to remind: tomorrow has no appointments, or all were reminded already.')
    return _prepare(actions, 'send_reminders', 'Send reminders for tomorrow?', [
        ['Date', tomorrow.strftime('%a, %d %b %Y')], ['Appointments', str(count)],
    ], {})


# ── Registry ─────────────────────────────────────────────────

def _text(description):
    return {'type': 'string', 'description': description}


_DATE = _text('YYYY-MM-DD')
_ID = {'type': 'integer'}

# name: (function, description for the model, parameters, required parameters)
_TOOLS = {
    'hospital_info': (hospital_info, 'Search hospital documents: visiting hours, fees, policies, insurance, departments, emergency services. Also gives the hospital phone, email and address.', {'query': _text('English keywords')}, ['query']),
    'find_doctors': (find_doctors, 'List approved doctors. Search by name, specialization or department in English, or leave empty for all.', {'search': _text('For example "cardio" or "Sharma"')}, []),
    'prepare_cancellation': (prepare_cancellation, 'Show a Confirm card to cancel an appointment. Get appointment_id from a lookup first.', {'appointment_id': _ID}, ['appointment_id']),
    'available_slots': (available_slots, 'Free appointment times of one doctor on one date.', {'doctor_id': _ID, 'date': _DATE}, ['doctor_id', 'date']),
    'prepare_booking': (prepare_booking, 'Show a Confirm card to book an appointment. Use only when the doctor, date and time are known.', {'doctor_id': _ID, 'date': _DATE, 'time': _text('HH:MM, 24-hour'), 'reason': _text('Short reason, if the patient gave one')}, ['doctor_id', 'date', 'time']),
    'my_appointments': (my_appointments, "The patient's own appointments.", {'period': {'type': 'string', 'enum': ['upcoming', 'past']}}, ['period']),
    'my_bills': (my_bills, "The patient's own bills and unpaid total.", {}, []),
    'my_prescriptions': (my_prescriptions, "The patient's own past consultations and prescriptions.", {}, []),
    'my_schedule': (my_schedule, "The doctor's own appointments in a date range. Defaults to today.", {'date_from': _DATE, 'date_to': _DATE}, []),
    'my_patients': (my_patients, 'Patients who have had an appointment with this doctor. Search by name or leave empty.', {'search': _text('Part of the name')}, []),
    'patient_history': (patient_history, "One of the doctor's patients: allergies, conditions, past visits. Get patient_id from a lookup first.", {'patient_id': _ID}, ['patient_id']),
    'my_reviews': (my_reviews, "The doctor's own patient ratings and comments.", {}, []),
    'hospital_stats': (hospital_stats, 'Current totals: patients, doctors, appointments, revenue, unpaid bills.', {}, []),
    'list_appointments': (list_appointments, 'All hospital appointments in a date range. Defaults to today.', {'date_from': _DATE, 'date_to': _DATE, 'status': {'type': 'string', 'enum': ['SCHEDULED', 'COMPLETED', 'CANCELLED']}}, []),
    'find_patients': (find_patients, 'Search patients by name, email or phone, or leave empty for the newest.', {'search': _text('Name, email or phone')}, []),
    'pending_doctors': (pending_doctors, 'Doctors waiting for approval.', {}, []),
    'unpaid_bills': (unpaid_bills, 'All unpaid bills, oldest first.', {}, []),
    'patient_feedback': (patient_feedback, 'Patient ratings and comments for all doctors.', {'only_critical': {'type': 'boolean', 'description': 'Only 1 and 2 star reviews'}}, []),
    'prepare_doctor_approval': (prepare_doctor_approval, 'Show a Confirm card to approve a pending doctor.', {'doctor_id': _ID}, ['doctor_id']),
    'prepare_reminders': (prepare_reminders, "Show a Confirm card to send reminders for tomorrow's appointments.", {}, []),
}

TOOLS_BY_ROLE = {
    'patient': ('hospital_info', 'find_doctors', 'available_slots', 'my_appointments', 'my_bills', 'my_prescriptions',
                'prepare_booking', 'prepare_cancellation'),
    'doctor': ('hospital_info', 'my_schedule', 'my_patients', 'patient_history', 'my_reviews', 'prepare_cancellation'),
    'admin': ('hospital_info', 'hospital_stats', 'list_appointments', 'find_patients', 'find_doctors', 'pending_doctors',
              'unpaid_bills', 'patient_feedback', 'prepare_doctor_approval', 'prepare_cancellation', 'prepare_reminders'),
}


def tool_schemas(role):
    return [
        {
            'type': 'function',
            'function': {
                'name': name,
                'description': _TOOLS[name][1],
                'parameters': {'type': 'object', 'properties': _TOOLS[name][2], 'required': _TOOLS[name][3]},
            },
        }
        for name in TOOLS_BY_ROLE[role]
    ]


def run_tool(user, name, arguments, actions):
    """Runs a tool the model asked for. Problems are returned to the model, not raised."""
    if name not in TOOLS_BY_ROLE[user.role]:
        return {'error': 'This tool is not available.'}
    function, _, properties, required = _TOOLS[name]
    arguments = {key: value for key, value in arguments.items() if key in properties and value is not None}
    missing = [key for key in required if key not in arguments]
    if missing:
        return {'error': f"Missing: {', '.join(missing)}"}
    try:
        return function(user, actions, **arguments)
    except ToolError as exc:
        return {'error': str(exc)}
    except Exception:
        logger.exception('Assistant tool %s failed', name)
        return {'error': 'This lookup failed.'}
