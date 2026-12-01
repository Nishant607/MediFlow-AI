from rest_framework import serializers
from apps.appointments.models import Appointment, AppointmentFeedback
from apps.doctors.models import DoctorProfile
from apps.patients.models import PatientProfile
from apps.users.serializers import DoctorProfileSerializer, PatientProfileSerializer
from apps.appointments.services import is_slot_bookable


class AppointmentFeedbackSerializer(serializers.ModelSerializer):
    patient_name = serializers.SerializerMethodField()
    doctor_id = serializers.IntegerField(source='doctor.id', read_only=True)
    doctor_name = serializers.SerializerMethodField()
    department_name = serializers.SerializerMethodField()
    specialization = serializers.CharField(source='doctor.specialization', read_only=True)
    appointment_date = serializers.DateField(source='appointment.appointment_date', read_only=True)
    appointment_time = serializers.TimeField(source='appointment.appointment_time', read_only=True)

    class Meta:
        model = AppointmentFeedback
        fields = (
            'id',
            'appointment',
            'appointment_date',
            'appointment_time',
            'patient_name',
            'doctor_id',
            'doctor_name',
            'department_name',
            'specialization',
            'rating',
            'comment',
            'status',
            'admin_note',
            'responded_at',
            'created_at',
        )
        read_only_fields = ('id', 'appointment', 'status', 'admin_note', 'responded_at', 'created_at')

    def get_patient_name(self, obj):
        return obj.patient.user.full_name if obj.patient and obj.patient.user else 'Patient'

    def get_doctor_name(self, obj):
        return obj.doctor.user.full_name if obj.doctor and obj.doctor.user else 'Doctor'

    def get_department_name(self, obj):
        if obj.doctor and obj.doctor.department:
            return obj.doctor.department.name
        return obj.doctor.specialization if obj.doctor else 'General'


class AppointmentSerializer(serializers.ModelSerializer):
    doctor = DoctorProfileSerializer(read_only=True)
    patient = PatientProfileSerializer(read_only=True)
    doctor_detail = serializers.SerializerMethodField()
    patient_detail = serializers.SerializerMethodField()
    has_feedback = serializers.SerializerMethodField()
    feedback = serializers.SerializerMethodField()

    class Meta:
        model = Appointment
        fields = (
            'id',
            'patient',
            'doctor',
            'doctor_detail',
            'patient_detail',
            'appointment_date',
            'appointment_time',
            'status',
            'reason',
            'has_feedback',
            'feedback',
            'created_at',
            'updated_at'
        )

    def _get_feedback_obj(self, obj):
        try:
            return obj.feedback
        except AppointmentFeedback.DoesNotExist:
            return None

    def get_has_feedback(self, obj):
        return self._get_feedback_obj(obj) is not None

    def get_feedback(self, obj):
        fb = self._get_feedback_obj(obj)
        if fb is None:
            return None
        return {
            'id': fb.id,
            'rating': fb.rating,
            'comment': fb.comment,
            'status': fb.status,
            'admin_note': fb.admin_note,
            'created_at': fb.created_at,
        }

    def get_doctor_detail(self, obj):
        if not obj.doctor:
            return None
        doc_user_name = obj.doctor.user.full_name if obj.doctor.user else ''
        dept_name = obj.doctor.department.name if obj.doctor.department else ''
        return {
            'user_full_name': doc_user_name,
            'department_name': dept_name,
            'specialization': obj.doctor.specialization or ''
        }

    def get_patient_detail(self, obj):
        if not obj.patient:
            return None
        patient_user_name = obj.patient.user.full_name if obj.patient.user else ''
        return {
            'user_full_name': patient_user_name
        }


class AppointmentCreateSerializer(serializers.ModelSerializer):
    doctor_id = serializers.PrimaryKeyRelatedField(
        queryset=DoctorProfile.objects.filter(is_approved=True),
        source='doctor',
        write_only=True
    )

    class Meta:
        model = Appointment
        fields = ('id', 'doctor_id', 'appointment_date', 'appointment_time', 'reason')

    def validate(self, attrs):
        doctor = attrs.get('doctor')
        target_date = attrs.get('appointment_date')
        target_time = attrs.get('appointment_time')

        is_valid, error_reason = is_slot_bookable(doctor, target_date, target_time)
        if not is_valid:
            raise serializers.ValidationError({"detail": error_reason})

        return attrs
