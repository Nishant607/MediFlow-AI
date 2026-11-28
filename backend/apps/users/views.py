from datetime import timedelta
import secrets
from django.core.mail import send_mail
from django.conf import settings
from rest_framework import generics, status, views
from rest_framework.response import Response
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.throttling import AnonRateThrottle
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from django.contrib.auth.signals import user_logged_in, user_login_failed
from django.utils import timezone

from apps.users.models import User, PasswordResetOTP
from apps.users.serializers import (
    PatientRegisterSerializer,
    DoctorRegisterSerializer,
    CustomTokenObtainPairSerializer,
    UserMeSerializer
)
from apps.users.permissions import IsAdmin
from apps.users.throttles import RegistrationThrottle
from django.db.models import Sum
from apps.billing.models import Invoice, InvoiceItem
from apps.patients.models import PatientProfile
from apps.doctors.models import DoctorProfile
from apps.appointments.models import Appointment


class PatientRegisterView(generics.CreateAPIView):
    permission_classes = [AllowAny]
    throttle_classes = [RegistrationThrottle]
    serializer_class = PatientRegisterSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        headers = self.get_success_headers(serializer.data)
        return Response(
            {
                "message": "Patient registration successful.",
                "user": UserMeSerializer(user).data
            },
            status=status.HTTP_201_CREATED,
            headers=headers
        )


class DoctorRegisterView(generics.CreateAPIView):
    permission_classes = [AllowAny]
    throttle_classes = [RegistrationThrottle]
    serializer_class = DoctorRegisterSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        headers = self.get_success_headers(serializer.data)
        return Response(
            {
                "message": "Registration successful. Your account is pending admin approval.",
                "user": UserMeSerializer(user).data
            },
            status=status.HTTP_201_CREATED,
            headers=headers
        )


class LoginThrottle(AnonRateThrottle):
    rate = '5/minute'


class CustomTokenObtainPairView(TokenObtainPairView):
    permission_classes = [AllowAny]
    serializer_class = CustomTokenObtainPairSerializer
    throttle_classes = [LoginThrottle]

    def post(self, request, *args, **kwargs):
        # Auto-seed demo accounts on first login attempt if they do not exist yet
        email = request.data.get('email', '').strip().lower()
        if email and ('mediflow.ai' in email):
            from apps.users.models import User
            if not User.objects.filter(email='admin@mediflow.ai').exists():
                try:
                    from django.core.management import call_command
                    call_command('seed_demo_data')
                except Exception as seed_err:
                    import logging
                    logging.getLogger(__name__).warning("Auto-seed error: %s", seed_err)

        serializer = self.get_serializer(data=request.data)
        try:
            serializer.is_valid(raise_exception=True)
        except Exception as exc:
            user_login_failed.send(
                sender=None,
                credentials=request.data,
                request=request
            )
            raise exc

        user = serializer.user
        user_logged_in.send(sender=user.__class__, request=request, user=user)
        return Response(serializer.validated_data, status=status.HTTP_200_OK)


class UserMeView(generics.RetrieveUpdateAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = UserMeSerializer

    def get_object(self):
        return self.request.user

    def update(self, request, *args, **kwargs):
        user = self.get_object()
        full_name = request.data.get('full_name')
        if full_name:
            user.full_name = full_name
            user.save()

        # Update password if provided
        current_password = request.data.get('current_password')
        new_password = request.data.get('new_password')
        if current_password and new_password:
            if not user.check_password(current_password):
                return Response({'detail': 'Current password is incorrect.'}, status=status.HTTP_400_BAD_REQUEST)
            if len(new_password) < 6:
                return Response({'detail': 'New password must be at least 6 characters long.'}, status=status.HTTP_400_BAD_REQUEST)
            user.set_password(new_password)
            user.save()

        # Update patient profile if provided
        if user.role == 'patient' and hasattr(user, 'patient_profile'):
            profile = user.patient_profile
            phone = request.data.get('phone')
            dob = request.data.get('date_of_birth') or request.data.get('dob')
            gender = request.data.get('gender')
            blood_group = request.data.get('blood_group')
            emergency_name = request.data.get('emergency_contact_name') or request.data.get('emergency_name')
            emergency_phone = request.data.get('emergency_contact_phone') or request.data.get('emergency_phone')
            emergency_relation = request.data.get('emergency_contact_relation') or request.data.get('emergency_relation')
            allergies = request.data.get('allergies')
            chronic_conditions = request.data.get('chronic_conditions')

            if phone is not None:
                profile.phone = phone
            if dob:
                profile.date_of_birth = dob
            if gender is not None:
                profile.gender = gender
            if blood_group is not None:
                profile.blood_group = blood_group
            if emergency_name is not None:
                profile.emergency_contact_name = emergency_name
            if emergency_phone is not None:
                profile.emergency_contact_phone = emergency_phone
            if emergency_relation is not None:
                profile.emergency_contact_relation = emergency_relation
            if allergies is not None:
                profile.allergies = allergies
            if chronic_conditions is not None:
                profile.chronic_conditions = chronic_conditions
            profile.save()

        # Update doctor profile if provided
        elif user.role == 'doctor' and hasattr(user, 'doctor_profile'):
            profile = user.doctor_profile
            specialization = request.data.get('specialization')
            available_time = request.data.get('available_time')
            qualification = request.data.get('qualification')
            experience_years = request.data.get('experience_years') or request.data.get('experience')

            if specialization is not None:
                profile.specialization = specialization
            if available_time is not None:
                profile.available_time = available_time
            if qualification is not None:
                profile.qualification = qualification
            if experience_years is not None:
                try:
                    profile.experience_years = int(experience_years)
                except (ValueError, TypeError):
                    pass
            profile.save()

        serializer = self.get_serializer(user)
        return Response(serializer.data, status=status.HTTP_200_OK)


class ForgotPasswordView(views.APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        email = request.data.get('email', '').strip().lower()
        if not email:
            return Response({'detail': 'Email address is required.'}, status=status.HTTP_400_BAD_REQUEST)

        user = User.objects.filter(email__iexact=email).first()
        if not user:
            # Consistent response for security to avoid email enumeration
            return Response({
                'message': 'If this email is registered, a 6-digit verification code has been sent.'
            }, status=status.HTTP_200_OK)

        # Invalidate previous unexpired OTPs
        PasswordResetOTP.objects.filter(user=user, is_used=False).update(is_used=True)

        otp_code = f"{secrets.randbelow(900000) + 100000}"
        expires_at = timezone.now() + timedelta(minutes=10)

        PasswordResetOTP.objects.create(
            user=user,
            otp_code=otp_code,
            expires_at=expires_at
        )

        # Send email with OTP code
        subject = 'MediFlow AI — Password Reset Verification Code'
        message = (
            f"Hello {user.full_name or 'User'},\n\n"
            f"You have requested to reset your password for your MediFlow AI account.\n\n"
            f"Your 6-digit verification code is:\n"
            f"   >> {otp_code} <<\n\n"
            f"This code will expire in 10 minutes.\n"
            f"If you did not request this, please ignore this email.\n\n"
            f"Warm regards,\n"
            f"MediFlow AI Clinical Team"
        )
        try:
            send_mail(
                subject=subject,
                message=message,
                from_email=getattr(settings, 'DEFAULT_FROM_EMAIL', 'noreply@mediflow.ai'),
                recipient_list=[user.email],
                fail_silently=False
            )
        except Exception as mail_err:
            import logging
            logging.getLogger(__name__).warning("Password reset email dispatch error: %s", mail_err)

        resp_payload = {
            'message': 'A 6-digit verification code has been sent to your registered email address.'
        }
        if getattr(settings, 'DEBUG', False) or getattr(settings, 'EMAIL_BACKEND', '').endswith('console.EmailBackend'):
            resp_payload['dev_otp'] = otp_code
            resp_payload['hint'] = f"Verification Code: {otp_code} (Console/Dev mode)"

        return Response(resp_payload, status=status.HTTP_200_OK)


class ResetPasswordView(views.APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        email = request.data.get('email', '').strip().lower()
        otp = request.data.get('otp', '').strip()
        new_password = request.data.get('new_password', '')
        confirm_password = request.data.get('confirm_password', '')

        if not email or not otp or not new_password:
            return Response({'detail': 'Email, verification code, and new password are required.'}, status=status.HTTP_400_BAD_REQUEST)

        if confirm_password and new_password != confirm_password:
            return Response({'detail': 'Passwords do not match.'}, status=status.HTTP_400_BAD_REQUEST)

        if len(new_password) < 6:
            return Response({'detail': 'New password must be at least 6 characters long.'}, status=status.HTTP_400_BAD_REQUEST)

        user = User.objects.filter(email__iexact=email).first()
        if not user:
            return Response({'detail': 'Invalid email or verification code.'}, status=status.HTTP_400_BAD_REQUEST)

        otp_record = PasswordResetOTP.objects.filter(
            user=user,
            otp_code=otp,
            is_used=False
        ).order_by('-created_at').first()

        if not otp_record or not otp_record.is_valid():
            return Response({'detail': 'Invalid or expired verification code. Please request a new one.'}, status=status.HTTP_400_BAD_REQUEST)

        user.set_password(new_password)
        user.save()

        otp_record.is_used = True
        otp_record.save()

        return Response({
            'message': 'Password has been reset successfully! You can now login with your new password.'
        }, status=status.HTTP_200_OK)


class AdminStatsView(views.APIView):
    permission_classes = [IsAdmin]

    def get(self, request):
        today = timezone.localtime().date()

        revenue_sum = InvoiceItem.objects.filter(
            invoice__status='PAID'
        ).aggregate(total=Sum('amount'))['total'] or 0

        stats = {
            "total_patients": PatientProfile.objects.count(),
            "total_approved_doctors": DoctorProfile.objects.filter(is_approved=True).count(),
            "pending_doctor_approvals": DoctorProfile.objects.filter(is_approved=False).count(),
            "total_appointments": Appointment.objects.count(),
            "todays_appointments": Appointment.objects.filter(appointment_date=today, status='SCHEDULED').count(),
            "total_revenue": f"{revenue_sum:.2f}",
            "pending_invoices_count": Invoice.objects.filter(status='PENDING').count(),
        }
        return Response(stats, status=status.HTTP_200_OK)
