import datetime
import os

from django.conf import settings
from django.core.management.base import BaseCommand

from apps.ai_assistant.models import DocumentChunk, KnowledgeDocument
from apps.departments.models import Department
from apps.doctors.models import DoctorProfile
from apps.patients.models import PatientProfile
from apps.users.models import User

# These passwords are public because they are in the repository.
# They are only ever assigned when DEBUG is on (local development).
LOCAL_PASSWORDS = {
    'admin': 'Admin@123',
    'doctor': 'Doctor@123',
    'patient': 'Patient@123',
}

PASSWORD_VARIABLES = {
    'admin': 'DEMO_ADMIN_PASSWORD',
    'doctor': 'DEMO_DOCTOR_PASSWORD',
    'patient': 'DEMO_PATIENT_PASSWORD',
}

FAQ_CHUNKS = [
    "MediFlow Hospital visiting hours are from 10:00 AM to 1:00 PM in the morning and 5:00 PM to 8:00 PM in the evening every day. ICU visits are restricted to 1 attendant at a time between 4:00 PM and 5:00 PM.",
    "Appointments can be booked online through the patient portal. Consultation fees are Rs. 500.00 per visit. Cancellations must be made before the appointment time.",
    "MediFlow offers emergency services 24 hours a day, 7 days a week, including a 24/7 trauma care unit and rapid response ambulance services. Ambulance helpline: 102.",
    "The Cardiology department is led by Dr. Rajesh Sharma, specializing in heart checkups, ECG, and cardiovascular care. General Medicine handles primary health checkups and routine diagnostics.",
]


class Command(BaseCommand):
    help = (
        'Creates the demo accounts and FAQ if they are missing. Safe to run on every deploy: '
        'it never overwrites a password or profile that someone has changed.'
    )

    def handle(self, *args, **options):
        admin = self._account(
            'admin@mediflow.ai', 'Hospital Administrator', 'admin',
            is_staff=True, is_superuser=True,
        )

        cardiology = Department.objects.filter(name='Cardiology').first()
        general = Department.objects.filter(name='General Medicine').first()

        self._doctor('doctor@mediflow.ai', 'Dr. Rajesh Sharma', {
            'specialization': 'Cardiologist',
            'experience_years': 10,
            'qualification': 'MBBS, MD (Cardiology)',
            'department': cardiology,
            'available_time': 'Mon-Sat, 9AM-5PM',
        })
        self._doctor('doctor.priya@mediflow.ai', 'Dr. Priya Patel', {
            'specialization': 'General Physician',
            'experience_years': 7,
            'qualification': 'MBBS',
            'department': general,
            'available_time': 'Mon-Fri, 10AM-6PM',
        })
        self._patient('patient@mediflow.ai', 'Rahul Verma', {
            'date_of_birth': datetime.date(1995, 5, 15), 'gender': 'Male', 'phone': '9876543210',
        })
        self._patient('patient.sneha@mediflow.ai', 'Sneha Kapoor', {
            'date_of_birth': datetime.date(1998, 8, 22), 'gender': 'Female', 'phone': '9876543211',
        })

        self._knowledge_base(admin)
        self.stdout.write(self.style.SUCCESS('Demo data check complete.'))

    def _account(self, email, full_name, role, **flags):
        variable = PASSWORD_VARIABLES[role]
        configured = os.environ.get(variable, '').strip()
        user = User.objects.filter(email__iexact=email).first()

        if user is None:
            password = configured or (LOCAL_PASSWORDS[role] if settings.DEBUG else '')
            if not password:
                self.stdout.write(f'Skipped {email}: set {variable} to create it.')
                return None
            user = User.objects.create_user(
                email=email, password=password, full_name=full_name, role=role, **flags
            )
            self.stdout.write(self.style.SUCCESS(f'Created {email}.'))
            return user

        if not settings.DEBUG and user.check_password(LOCAL_PASSWORDS[role]):
            if configured and configured != LOCAL_PASSWORDS[role]:
                user.set_password(configured)
                user.save(update_fields=['password'])
                self.stdout.write(self.style.SUCCESS(f'Replaced the public password of {email}.'))
            else:
                self.stdout.write(self.style.WARNING(
                    f'WARNING: {email} still uses the public demo password. Set {variable} and redeploy.'
                ))
        return user

    def _doctor(self, email, full_name, profile):
        user = self._account(email, full_name, 'doctor')
        if user:
            DoctorProfile.objects.get_or_create(user=user, defaults={**profile, 'is_approved': True})

    def _patient(self, email, full_name, profile):
        user = self._account(email, full_name, 'patient')
        if user:
            PatientProfile.objects.get_or_create(user=user, defaults=profile)

    def _knowledge_base(self, admin):
        document, _ = KnowledgeDocument.objects.get_or_create(
            title='MediFlow Hospital General FAQ & Policy Guide',
            defaults={'category': 'FAQ', 'uploaded_by': admin, 'is_active': True},
        )
        if not document.chunks.exists():
            DocumentChunk.objects.bulk_create([
                DocumentChunk(document=document, chunk_index=index, chunk_text=text)
                for index, text in enumerate(FAQ_CHUNKS)
            ])
