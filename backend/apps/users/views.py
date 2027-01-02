import logging
from django.db import transaction
from rest_framework import generics, serializers, status, views
from rest_framework.response import Response
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework_simplejwt.views import TokenObtainPairView
from django.contrib.auth.signals import user_logged_in, user_login_failed
from django.utils import timezone
from django.utils.html import escape

from apps.users.models import User
from apps.users.otp import consume_otp, issue_otp
from apps.users.serializers import (
    PatientRegisterSerializer,
    DoctorRegisterSerializer,
    CustomTokenObtainPairSerializer,
    DoctorProfileUpdateSerializer,
    PatientProfileSerializer,
    UserMeSerializer,
    check_password_strength,
    validate_photo,
)
from apps.users.preferences import clean_preferences
from apps.users.permissions import IsAdmin
from apps.users.throttles import (
    LoginAccountThrottle,
    LoginThrottle,
    PasswordResetAccountThrottle,
    PasswordResetThrottle,
    RegistrationThrottle,
)
from apps.notifications.dispatch import notify_after_commit
from django.db.models import Sum
from apps.billing.models import Invoice, InvoiceItem
from apps.patients.models import PatientProfile
from apps.doctors.models import DoctorProfile
from apps.appointments.models import Appointment

logger = logging.getLogger(__name__)


def first_error(detail):
    """Returns the first readable message in a (possibly nested) DRF error."""
    while isinstance(detail, (dict, list)) and detail:
        detail = next(iter(detail.values())) if isinstance(detail, dict) else detail[0]
    return str(detail)


class PatientRegisterView(generics.CreateAPIView):
    authentication_classes = []  # An expired token must not block a public page.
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
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [RegistrationThrottle]
    serializer_class = DoctorRegisterSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        from apps.notifications.tasks import send_doctor_registration_pending_notification
        notify_after_commit(send_doctor_registration_pending_notification, user.doctor_profile.id)
        headers = self.get_success_headers(serializer.data)
        return Response(
            {
                "message": "Registration successful. Your account is pending admin approval.",
                "user": UserMeSerializer(user).data
            },
            status=status.HTTP_201_CREATED,
            headers=headers
        )


class CustomTokenObtainPairView(TokenObtainPairView):
    permission_classes = [AllowAny]
    serializer_class = CustomTokenObtainPairSerializer
    throttle_classes = [LoginThrottle, LoginAccountThrottle]

    def post(self, request, *args, **kwargs):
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

    # Shorter names that the frontend may also send.
    PATIENT_FIELD_ALIASES = {
        'phone': ('phone',),
        'date_of_birth': ('date_of_birth', 'dob'),
        'gender': ('gender',),
        'blood_group': ('blood_group',),
        'emergency_contact_name': ('emergency_contact_name', 'emergency_name'),
        'emergency_contact_phone': ('emergency_contact_phone', 'emergency_phone'),
        'emergency_contact_relation': ('emergency_contact_relation', 'emergency_relation'),
        'allergies': ('allergies',),
        'chronic_conditions': ('chronic_conditions',),
    }
    DOCTOR_FIELD_ALIASES = {
        'specialization': ('specialization',),
        'qualification': ('qualification',),
        'available_time': ('available_time',),
        'experience_years': ('experience_years', 'experience'),
    }

    def _profile_serializer(self, user, data):
        if user.role == 'patient' and hasattr(user, 'patient_profile'):
            profile, aliases, serializer_class = (
                user.patient_profile, self.PATIENT_FIELD_ALIASES, PatientProfileSerializer
            )
        elif user.role == 'doctor' and hasattr(user, 'doctor_profile'):
            profile, aliases, serializer_class = (
                user.doctor_profile, self.DOCTOR_FIELD_ALIASES, DoctorProfileUpdateSerializer
            )
        else:
            return None

        changes = {}
        for field, names in aliases.items():
            value = next((data[name] for name in names if data.get(name) is not None), None)
            # An empty date input means "not filled in".
            if value is None or (field == 'date_of_birth' and value == ''):
                continue
            changes[field] = value
        return serializer_class(profile, data=changes, partial=True)

    def update(self, request, *args, **kwargs):
        user = self.get_object()
        new_password = str(request.data.get('new_password') or '').strip()
        reset_otp = str(request.data.get('reset_otp') or '').strip()
        try:
            if reset_otp and new_password:
                # Outside the transaction below, so that wrong guesses stay counted.
                check_password_strength(new_password, user)
                if not consume_otp(user, reset_otp):
                    raise serializers.ValidationError('Invalid or expired OTP code.')
                user.set_password(new_password)

            # All or nothing: a rejected field must not leave a half-saved profile.
            with transaction.atomic():
                self._apply_update(user, request.data)
        except serializers.ValidationError as exc:
            return Response(
                {'detail': first_error(exc.detail), 'errors': exc.detail},
                status=status.HTTP_400_BAD_REQUEST
            )
        return Response(self.get_serializer(user).data, status=status.HTTP_200_OK)

    def _apply_update(self, user, data):
        full_name = data.get('full_name')
        if full_name:
            user.full_name = serializers.CharField(max_length=255).run_validation(full_name)

        if 'preferences' in data:
            user.preferences = clean_preferences(user, data['preferences'])
        if 'photo' in data:
            user.photo = validate_photo(data['photo'])

        profile_serializer = self._profile_serializer(user, data)
        if profile_serializer is not None:
            profile_serializer.is_valid(raise_exception=True)
            profile_serializer.save()

        new_password = str(data.get('new_password') or '').strip()
        current_password = str(data.get('current_password') or '').strip()
        if new_password and current_password and not data.get('reset_otp'):
            if not user.check_password(current_password):
                raise serializers.ValidationError('Current password is incorrect.')
            check_password_strength(new_password, user)
            user.set_password(new_password)
        user.save()

class ForgotPasswordView(views.APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [PasswordResetThrottle, PasswordResetAccountThrottle]

    def post(self, request):
        email = str(request.data.get('email') or '').strip()
        if not email:
            return Response({'detail': 'Email address is required.'}, status=status.HTTP_400_BAD_REQUEST)

        # The same answer whether or not the account exists, so emails cannot be probed.
        sent = Response({
            'message': 'If this email is registered, a 6-digit verification code has been sent.'
        }, status=status.HTTP_200_OK)

        user = User.objects.filter(email__iexact=email).first()
        if not user:
            return sent

        otp_code = issue_otp(user)

        subject = 'MediFlow AI — Password Reset Verification Code'
        plain_message = (
            f"Hello {user.full_name or 'User'},\n\n"
            f"You have requested to reset your password for your MediFlow AI account.\n\n"
            f"Your 6-digit verification code is:\n"
            f"   >> {otp_code} <<\n\n"
            f"This code will expire in 10 minutes.\n"
            f"If you did not request this, please ignore this email.\n\n"
            f"Warm regards,\n"
            f"MediFlow AI Clinical Team"
        )
        html_message = (
            f'<!DOCTYPE html>'
            f'<html>'
            f'<body style="font-family:\'Segoe UI\',Helvetica,Arial,sans-serif;background-color:#f8fafc;margin:0;padding:24px;color:#1e293b;">'
            f'<div style="max-width:520px;margin:0 auto;background:#ffffff;border-radius:16px;border:1px solid #e2e8f0;overflow:hidden;box-shadow:0 4px 6px -1px rgba(0,0,0,0.05);">'
            f'  <div style="background:linear-gradient(135deg,#0098A6,#0284c7);padding:24px;text-align:center;color:#ffffff;">'
            f'    <h1 style="margin:0;font-size:22px;font-weight:700;letter-spacing:-0.5px;">MediFlow AI</h1>'
            f'    <p style="margin:4px 0 0;font-size:12px;opacity:0.9;">Clinical Healthcare Platform</p>'
            f'  </div>'
            f'  <div style="padding:28px 24px;">'
            f'    <p style="font-size:14px;margin-top:0;">Hello <strong>{escape(user.full_name or "User")}</strong>,</p>'
            f'    <p style="font-size:13px;color:#475569;line-height:1.5;">You requested to reset your password for your MediFlow account. Use the 6-digit code below to set your new password:</p>'
            f'    <div style="background:#f0fdfa;border:2px dashed #0098A6;border-radius:12px;padding:16px;text-align:center;margin:20px 0;">'
            f'      <div style="font-size:11px;font-weight:700;text-transform:uppercase;color:#0098A6;letter-spacing:1px;margin-bottom:6px;">Verification Code</div>'
            f'      <div style="font-family:monospace;font-size:32px;font-weight:800;letter-spacing:8px;color:#0f766e;">{otp_code}</div>'
            f'    </div>'
            f'    <p style="font-size:12px;color:#64748b;margin-bottom:0;">This code will expire in <strong>10 minutes</strong>. If you did not request this reset, you can safely ignore this email.</p>'
            f'  </div>'
            f'  <div style="background:#f1f5f9;padding:14px 24px;text-align:center;font-size:11px;color:#64748b;border-top:1px solid #e2e8f0;">'
            f'    &copy; MediFlow AI Clinical Systems &bull; 24/7 Healthcare'
            f'  </div>'
            f'</div>'
            f'</body>'
            f'</html>'
        )
        from apps.notifications.email_service import dispatch_email
        email_sent = dispatch_email(
            recipient_email=user.email,
            subject=subject,
            plain_text=plain_message,
            html_content=html_message
        )

        if not email_sent:
            logger.warning("Password reset email could not be sent to user %s", user.pk)
            return Response({
                'detail': 'Unable to send verification email right now. Please try again in a moment.'
            }, status=status.HTTP_503_SERVICE_UNAVAILABLE)

        return sent


class ResetPasswordView(views.APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [PasswordResetThrottle]

    def post(self, request):
        email = str(request.data.get('email') or '').strip()
        otp = str(request.data.get('otp') or '').strip()
        new_password = str(request.data.get('new_password') or '')
        confirm_password = str(request.data.get('confirm_password') or '')

        if not email or not otp or not new_password:
            return Response({'detail': 'Email, verification code, and new password are required.'}, status=status.HTTP_400_BAD_REQUEST)

        if confirm_password and new_password != confirm_password:
            return Response({'detail': 'Passwords do not match.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            check_password_strength(new_password)
        except serializers.ValidationError as exc:
            return Response({'detail': first_error(exc.detail)}, status=status.HTTP_400_BAD_REQUEST)

        user = User.objects.filter(email__iexact=email).first()
        if not user or not consume_otp(user, otp):
            return Response({'detail': 'Invalid or expired verification code. Please request a new one.'}, status=status.HTTP_400_BAD_REQUEST)

        user.set_password(new_password)
        user.save()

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
