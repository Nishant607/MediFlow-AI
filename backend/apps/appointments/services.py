import re
from datetime import datetime, timedelta, time
from django.utils import timezone
from apps.appointments.constants import (
    CLINIC_START_TIME,
    CLINIC_END_TIME,
    SLOT_DURATION_MINUTES,
    CLINIC_CLOSED_WEEKDAY
)
from apps.appointments.models import Appointment
from apps.doctors.names import bare_doctor_name

DAY_MAP = {
    'mon': 0, 'tue': 1, 'wed': 2, 'thu': 3, 'fri': 4, 'sat': 5, 'sun': 6,
    'monday': 0, 'tuesday': 1, 'wednesday': 2, 'thursday': 3, 'friday': 4, 'saturday': 5, 'sunday': 6
}


def parse_doctor_schedule(available_time_str):
    """
    Parses doctor schedule strings like:
    'Mon-Fri, 10AM-6PM', 'Mon-Sat, 9AM-5PM', 'Mon-Sat, 09:00 - 17:00'
    Returns (allowed_weekdays: set(int), start_time: time, end_time: time)
    """
    default_start = CLINIC_START_TIME
    default_end = CLINIC_END_TIME
    default_days = {0, 1, 2, 3, 4, 5, 6} if CLINIC_CLOSED_WEEKDAY == -1 else {0, 1, 2, 3, 4, 5}

    if not available_time_str or not isinstance(available_time_str, str):
        return default_days, default_start, default_end

    text = available_time_str.strip().lower()

    # 1. Parse days
    allowed_days = set()
    range_match = re.search(r'([a-z]+)\s*-\s*([a-z]+)', text)
    if range_match:
        d1 = DAY_MAP.get(range_match.group(1)[:3])
        d2 = DAY_MAP.get(range_match.group(2)[:3])
        if d1 is not None and d2 is not None:
            if d1 <= d2:
                allowed_days = set(range(d1, d2 + 1))
            else:
                allowed_days = set(range(d1, 7)).union(range(0, d2 + 1))

    if not allowed_days:
        for word in re.findall(r'[a-z]+', text):
            prefix = word[:3]
            if prefix in DAY_MAP:
                allowed_days.add(DAY_MAP[prefix])

    if not allowed_days:
        allowed_days = default_days

    # 2. Parse times
    start_time = default_start
    end_time = default_end

    time_matches = re.findall(r'(\d{1,2})(?::(\d{2}))?\s*(am|pm)?', text)
    valid_times = []
    for h_str, m_str, meridiem in time_matches:
        h = int(h_str)
        m = int(m_str) if m_str else 0
        if meridiem == 'pm' and h < 12:
            h += 12
        elif meridiem == 'am' and h == 12:
            h = 0
        if 0 <= h <= 23 and 0 <= m <= 59:
            valid_times.append(time(h, m))

    if len(valid_times) >= 2:
        start_time = valid_times[0]
        end_time = valid_times[1]
        if start_time >= end_time:  # For example '9-5' without AM/PM
            start_time, end_time = default_start, default_end

    return allowed_days, start_time, end_time


def generate_clinic_slots(start_time=None, end_time=None):
    """Generates all 30-minute time slots that finish by end_time."""
    start = start_time or CLINIC_START_TIME
    end = end_time or CLINIC_END_TIME
    slots = []
    current_dt = datetime.combine(datetime.today(), start)
    end_dt = datetime.combine(datetime.today(), end)

    while current_dt + timedelta(minutes=SLOT_DURATION_MINUTES) <= end_dt:
        slots.append(current_dt.time())
        current_dt += timedelta(minutes=SLOT_DURATION_MINUTES)
    return slots


def get_available_slots(doctor, target_date):
    """
    Returns available time slots for a given doctor and date.
    Returns dict:
    {
        "is_closed": bool,
        "message": str,
        "available_slots": [{"time": "09:00", "available": bool}, ...]
    }
    """
    if isinstance(target_date, str):
        try:
            target_date = datetime.strptime(target_date, '%Y-%m-%d').date()
        except ValueError:
            return {"is_closed": False, "message": "Invalid date format. Use YYYY-MM-DD.", "available_slots": []}

    today = timezone.localtime().date()
    now_time = timezone.localtime().time()

    if CLINIC_CLOSED_WEEKDAY >= 0 and target_date.weekday() == CLINIC_CLOSED_WEEKDAY:
        return {"is_closed": True, "message": "Clinic is closed on Sundays.", "available_slots": []}

    if not doctor.is_approved:
        return {"is_closed": True, "message": "Doctor is pending admin approval.", "available_slots": []}

    # Check doctor's specific schedule
    doctor_avail = getattr(doctor, 'available_time', '')
    allowed_days, start_time, end_time = parse_doctor_schedule(doctor_avail)

    if target_date.weekday() not in allowed_days:
        day_name = target_date.strftime('%A')
        return {
            "is_closed": True,
            "message": f"Dr. {bare_doctor_name(doctor.user.full_name)} is not available on {day_name}s ({doctor_avail or 'Off Duty'}).",
            "available_slots": []
        }

    all_slots = generate_clinic_slots(start_time, end_time)

    # Query booked slots for this doctor on target_date
    booked_times = set(
        Appointment.objects.filter(
            doctor=doctor,
            appointment_date=target_date,
            status='SCHEDULED'
        ).values_list('appointment_time', flat=True)
    )

    available_slots = []
    for slot_time in all_slots:
        is_booked = slot_time in booked_times
        # Past slots for today or prior dates are marked not available so UI cuts them out!
        is_past = (target_date < today) or (target_date == today and slot_time <= now_time)
        available = not (is_booked or is_past)
        display_str = slot_time.strftime('%I:%M %p')
        available_slots.append({
            "time": slot_time.strftime('%H:%M'),
            "display_time": display_str,
            "available": available
        })

    return {
        "is_closed": False,
        "message": "",
        "available_slots": available_slots
    }


def is_slot_bookable(doctor, target_date, target_time):
    """
    Validates if a specific doctor, date, and time slot is bookable.
    Returns tuple: (is_valid: bool, error_reason: str or None)
    """
    if isinstance(target_date, str):
        try:
            target_date = datetime.strptime(target_date, '%Y-%m-%d').date()
        except ValueError:
            return False, 'Invalid date format. Use YYYY-MM-DD.'

    if isinstance(target_time, str):
        try:
            # Parse '09:00' or '09:00:00'
            time_parts = [int(p) for p in target_time.split(':')]
            target_time = time(time_parts[0], time_parts[1])
        except (ValueError, IndexError):
            return False, 'Invalid time format. Use HH:MM.'

    today = timezone.localtime().date()
    now_time = timezone.localtime().time()

    if target_date < today:
        return False, 'Cannot book appointments for past dates.'

    if CLINIC_CLOSED_WEEKDAY >= 0 and target_date.weekday() == CLINIC_CLOSED_WEEKDAY:
        return False, 'Clinic is closed on Sundays.'

    if not doctor.is_approved:
        return False, 'Doctor is not approved for appointments.'

    doctor_avail = getattr(doctor, 'available_time', '')
    allowed_days, start_time, end_time = parse_doctor_schedule(doctor_avail)

    if target_date.weekday() not in allowed_days:
        return False, f"Doctor is not available on {target_date.strftime('%A')}s ({doctor_avail})."

    all_slots = generate_clinic_slots(start_time, end_time)
    if target_time not in all_slots:
        return False, f"Selected time is outside doctor's consultation hours ({start_time.strftime('%I:%M %p')} - {end_time.strftime('%I:%M %p')})."

    if target_date == today and target_time <= now_time:
        return False, 'Cannot book a time slot in the past.'

    is_already_booked = Appointment.objects.filter(
        doctor=doctor,
        appointment_date=target_date,
        appointment_time=target_time,
        status='SCHEDULED'
    ).exists()

    if is_already_booked:
        return False, 'This time slot is already booked.'

    return True, None
