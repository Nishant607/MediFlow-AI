from datetime import datetime
from django.db import IntegrityError, transaction
from django.db.models import Avg, Count, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, status, views
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.appointments.models import Appointment, AppointmentFeedback
from apps.appointments.serializers import (
    AppointmentSerializer,
    AppointmentCreateSerializer,
    AppointmentFeedbackSerializer
)
from apps.users.permissions import IsPatient, IsDoctor, IsApprovedDoctor, IsAdmin
from apps.audit.models import AuditLog
from apps.audit.signals import get_client_ip


class AppointmentCreateView(generics.CreateAPIView):
    permission_classes = [IsPatient]
    serializer_class = AppointmentCreateSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        patient_profile = request.user.patient_profile
        doctor = serializer.validated_data['doctor']
        appointment_date = serializer.validated_data['appointment_date']
        appointment_time = serializer.validated_data['appointment_time']
        reason = serializer.validated_data.get('reason', '')

        try:
            with transaction.atomic():
                appointment = Appointment.objects.create(
                    patient=patient_profile,
                    doctor=doctor,
                    appointment_date=appointment_date,
                    appointment_time=appointment_time,
                    reason=reason,
                    status='SCHEDULED'
                )

                # Record Audit Log
                ip = get_client_ip(request)
                AuditLog.objects.create(
                    user=request.user,
                    action='APPOINTMENT_BOOKED',
                    ip_address=ip
                )

        except IntegrityError:
            return Response(
                {"detail": "This slot was just booked by someone else, please choose another."},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Dispatch confirmation email and in-app notifications to Patient & Doctor
        try:
            from apps.notifications.tasks import send_appointment_booked_notification
            try:
                send_appointment_booked_notification.delay(appointment.id)
            except Exception:
                send_appointment_booked_notification(appointment.id)
        except Exception:
            pass

        return Response(
            {
                "message": "Appointment booked successfully.",
                "appointment": AppointmentSerializer(appointment).data
            },
            status=status.HTTP_201_CREATED
        )


class MyAppointmentsView(generics.ListAPIView):
    permission_classes = [IsPatient]
    serializer_class = AppointmentSerializer

    def get_queryset(self):
        patient_profile = self.request.user.patient_profile
        queryset = Appointment.objects.filter(patient=patient_profile).select_related(
            'doctor__user', 'doctor__department', 'feedback'
        )
        
        filter_param = self.request.query_params.get('filter')
        today = timezone.localtime().date()

        if filter_param == 'upcoming':
            # Upcoming: date in future OR (date is today AND status=SCHEDULED)
            queryset = queryset.filter(status='SCHEDULED', appointment_date__gte=today)
        elif filter_param == 'past':
            # Past: date in past OR status != SCHEDULED (COMPLETED, CANCELLED, etc.)
            queryset = queryset.filter(Q(appointment_date__lt=today) | ~Q(status='SCHEDULED'))

        return queryset.order_by('-appointment_date', '-appointment_time')


class DoctorScheduleView(generics.ListAPIView):
    permission_classes = [IsApprovedDoctor]
    serializer_class = AppointmentSerializer

    def get_queryset(self):
        doctor_profile = self.request.user.doctor_profile
        date_str = self.request.query_params.get('date')
        status_param = self.request.query_params.get('status')

        if date_str:
            try:
                target_date = datetime.strptime(date_str, '%Y-%m-%d').date()
            except ValueError:
                target_date = timezone.localtime().date()
        else:
            target_date = timezone.localtime().date()

        queryset = Appointment.objects.filter(
            doctor=doctor_profile,
            appointment_date=target_date
        ).select_related('patient__user', 'doctor__user', 'doctor__department')

        if status_param and status_param.upper() != 'ALL':
            queryset = queryset.filter(status=status_param.upper())
        else:
            queryset = queryset.exclude(status='CANCELLED')

        return queryset.order_by('appointment_time')


class AdminAppointmentsListView(generics.ListAPIView):
    permission_classes = [IsAdmin]
    serializer_class = AppointmentSerializer

    def get_queryset(self):
        queryset = Appointment.objects.select_related(
            'doctor__user', 'doctor__department', 'patient__user', 'feedback'
        ).order_by('-appointment_date', 'appointment_time')

        status_param = self.request.query_params.get('status')
        date_str = self.request.query_params.get('date')
        if status_param:
            queryset = queryset.filter(status=status_param.upper())
        if date_str:
            try:
                d = datetime.strptime(date_str, '%Y-%m-%d').date()
                queryset = queryset.filter(appointment_date=d)
            except ValueError:
                pass
        return queryset


class CancelAppointmentView(views.APIView):
    permission_classes = [IsPatient | IsDoctor | IsAdmin]

    def patch(self, request, pk):
        appointment = get_object_or_404(Appointment, pk=pk)

        # Enforce strict ownership / authorization check
        user = request.user
        is_owner_patient = (user.role == 'patient' and hasattr(user, 'patient_profile') and appointment.patient == user.patient_profile)
        is_tied_doctor = (user.role == 'doctor' and hasattr(user, 'doctor_profile') and appointment.doctor == user.doctor_profile)
        is_admin = (user.role == 'admin' or user.is_staff)

        if not (is_owner_patient or is_tied_doctor or is_admin):
            return Response(
                {"detail": "You do not have permission to cancel this appointment."},
                status=status.HTTP_403_FORBIDDEN
            )

        if appointment.status == 'CANCELLED':
            return Response(
                {"detail": "This appointment has already been cancelled."},
                status=status.HTTP_400_BAD_REQUEST
            )

        if appointment.status == 'COMPLETED':
            return Response(
                {"detail": "Completed appointments cannot be cancelled."},
                status=status.HTTP_400_BAD_REQUEST
            )

        appointment.status = 'CANCELLED'
        appointment.save()

        # Record AuditLog
        ip = get_client_ip(request)
        AuditLog.objects.create(
            user=request.user,
            action='APPOINTMENT_CANCELLED',
            ip_address=ip
        )

        # Dispatch cancellation email and in-app notifications
        try:
            from apps.notifications.tasks import send_appointment_cancelled_notification
            try:
                send_appointment_cancelled_notification.delay(appointment.id)
            except Exception:
                send_appointment_cancelled_notification(appointment.id)
        except Exception:
            pass

        return Response(
            {
                "message": "Appointment cancelled successfully.",
                "appointment": AppointmentSerializer(appointment).data
            },
            status=status.HTTP_200_OK
        )


class DoctorPatientCountView(views.APIView):
    permission_classes = [IsApprovedDoctor]

    def get(self, request):
        doctor_profile = request.user.doctor_profile
        total_patients_seen = Appointment.objects.filter(
            doctor=doctor_profile
        ).values('patient').distinct().count()
        return Response({"total_patients_seen": total_patients_seen}, status=status.HTTP_200_OK)


class SubmitAppointmentFeedbackView(views.APIView):
    """Allows a patient to submit a 1–5 star rating & review once for a completed appointment."""
    permission_classes = [IsPatient]

    def post(self, request, pk):
        appointment = get_object_or_404(
            Appointment.objects.select_related('patient__user', 'doctor__user', 'doctor__department'),
            pk=pk
        )
        patient_profile = request.user.patient_profile
        if appointment.patient != patient_profile:
            return Response(
                {"detail": "You can only rate your own appointments."},
                status=status.HTTP_403_FORBIDDEN
            )

        if appointment.status != 'COMPLETED':
            return Response(
                {"detail": "Feedback can only be submitted after your consultation is completed."},
                status=status.HTTP_400_BAD_REQUEST
            )

        if hasattr(appointment, 'feedback'):
            return Response(
                {"detail": "You have already submitted feedback for this consultation."},
                status=status.HTTP_400_BAD_REQUEST
            )

        raw_rating = request.data.get('rating')
        try:
            rating = int(raw_rating)
        except (TypeError, ValueError):
            rating = 0

        if rating < 1 or rating > 5:
            return Response(
                {"detail": "Rating must be an integer between 1 and 5."},
                status=status.HTTP_400_BAD_REQUEST
            )

        comment = (request.data.get('comment') or '').strip()

        feedback = AppointmentFeedback.objects.create(
            appointment=appointment,
            patient=patient_profile,
            doctor=appointment.doctor,
            rating=rating,
            comment=comment,
            status='UNDER_REVIEW'
        )

        # Notify Doctor & Admins
        try:
            from apps.notifications.tasks import send_feedback_submitted_notification
            try:
                send_feedback_submitted_notification.delay(feedback.id)
            except Exception:
                send_feedback_submitted_notification(feedback.id)
        except Exception:
            pass

        return Response(
            {
                "message": "Thank you! Your feedback has been submitted.",
                "feedback": AppointmentFeedbackSerializer(feedback).data
            },
            status=status.HTTP_201_CREATED
        )


class FeedbackListView(views.APIView):
    """Lists real-time feedback & summary metrics scoped to Admin (all), Doctor (own), or Patient (own)."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        base_qs = AppointmentFeedback.objects.select_related(
            'appointment', 'patient__user', 'doctor__user', 'doctor__department'
        )

        if user.role == 'admin' or user.is_staff:
            scoped_qs = base_qs
        elif user.role == 'doctor' and hasattr(user, 'doctor_profile'):
            scoped_qs = base_qs.filter(doctor=user.doctor_profile)
        elif user.role == 'patient' and hasattr(user, 'patient_profile'):
            scoped_qs = base_qs.filter(patient=user.patient_profile)
        else:
            scoped_qs = base_qs.none()

        # Real summary stats over scoped feedback
        agg = scoped_qs.aggregate(avg=Avg('rating'), total=Count('id'))
        total_reviews = agg['total'] or 0
        avg_rating = round(float(agg['avg']), 1) if agg['avg'] is not None else None
        positive_count = scoped_qs.filter(rating__gte=4).count()
        satisfaction_rate = round((positive_count / total_reviews) * 100) if total_reviews > 0 else 0
        open_grievances = scoped_qs.filter(status='UNDER_REVIEW').count()

        # Apply optional query filters
        filtered_qs = scoped_qs
        rating_param = request.query_params.get('rating')
        status_param = request.query_params.get('status')
        search_param = (request.query_params.get('search') or '').strip()

        if rating_param and rating_param.upper() != 'ALL':
            if rating_param.upper() == 'CRITICAL':
                filtered_qs = filtered_qs.filter(rating__lte=2)
            else:
                try:
                    filtered_qs = filtered_qs.filter(rating=int(rating_param))
                except ValueError:
                    pass

        if status_param and status_param.upper() != 'ALL':
            filtered_qs = filtered_qs.filter(status=status_param.upper())

        if search_param:
            filtered_qs = filtered_qs.filter(
                Q(patient__user__full_name__icontains=search_param)
                | Q(doctor__user__full_name__icontains=search_param)
                | Q(doctor__department__name__icontains=search_param)
                | Q(comment__icontains=search_param)
            )

        serializer = AppointmentFeedbackSerializer(filtered_qs, many=True)
        return Response({
            'results': serializer.data,
            'summary': {
                'average_rating': avg_rating,
                'total_reviews': total_reviews,
                'satisfaction_rate': satisfaction_rate,
                'open_grievances': open_grievances,
            }
        }, status=status.HTTP_200_OK)


class RespondFeedbackView(views.APIView):
    """Allows Admin to save an administrative note, resolve feedback, and notify the patient."""
    permission_classes = [IsAdmin]

    def patch(self, request, pk):
        feedback = get_object_or_404(
            AppointmentFeedback.objects.select_related('patient__user', 'doctor__user'),
            pk=pk
        )
        admin_note = (request.data.get('admin_note') or '').strip()
        new_status = (request.data.get('status') or 'RESOLVED').upper()
        if new_status not in ('UNDER_REVIEW', 'RESOLVED'):
            new_status = 'RESOLVED'

        feedback.admin_note = admin_note
        feedback.status = new_status
        feedback.responded_by = request.user
        feedback.responded_at = timezone.now()
        feedback.save()

        # Notify the patient that Admin responded to their feedback
        try:
            from apps.notifications.models import Notification
            doc_name = feedback.doctor.user.full_name if feedback.doctor and feedback.doctor.user else 'your doctor'
            note_preview = f' Note: "{admin_note[:100]}"' if admin_note else ''
            Notification.objects.create(
                user=feedback.patient.user,
                notification_type='FEEDBACK_RESOLVED',
                message=f"Admin reviewed your feedback for Dr. {doc_name} ({feedback.status.replace('_', ' ').title()}).{note_preview}"
            )
        except Exception:
            pass

        return Response(
            {
                "message": "Feedback response saved successfully.",
                "feedback": AppointmentFeedbackSerializer(feedback).data
            },
            status=status.HTTP_200_OK
        )
