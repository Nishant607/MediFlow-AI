import re

from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import Avg, Count
from django.utils import timezone
from apps.users.models import User
from apps.patients.models import PatientProfile
from apps.doctors.models import DoctorProfile
from apps.departments.models import Department
from apps.users.preferences import get_preferences

MAX_PHOTO_LENGTH = 150_000


def validate_birth_date(value):
    if value and value > timezone.localdate():
        raise serializers.ValidationError('Date of birth cannot be in the future.')
    return value


def check_password_strength(password, user=None):
    """Applies AUTH_PASSWORD_VALIDATORS and reports problems as a normal API error."""
    try:
        validate_password(password, user=user)
    except DjangoValidationError as exc:
        raise serializers.ValidationError(list(exc.messages))


class RegistrationChecksMixin:
    """Email and password rules shared by patient and doctor registration."""

    def validate_email(self, value):
        value = value.strip().lower()
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError('user with this email already exists.')
        return value

    def validate(self, attrs):
        user = User(email=attrs['email'], full_name=attrs.get('full_name', ''))
        try:
            check_password_strength(attrs['password'], user)
        except serializers.ValidationError as exc:
            raise serializers.ValidationError({'password': exc.detail})
        return attrs


class DepartmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Department
        fields = ('id', 'name', 'description')


class PatientProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = PatientProfile
        fields = (
            'id',
            'date_of_birth',
            'gender',
            'phone',
            'blood_group',
            'emergency_contact_name',
            'emergency_contact_phone',
            'emergency_contact_relation',
            'allergies',
            'chronic_conditions',
        )

    def validate_date_of_birth(self, value):
        return validate_birth_date(value)


class DoctorProfileSerializer(serializers.ModelSerializer):
    department = DepartmentSerializer(read_only=True)
    department_detail = DepartmentSerializer(source='department', read_only=True)
    user_detail = serializers.SerializerMethodField()
    average_rating = serializers.SerializerMethodField()
    review_count = serializers.SerializerMethodField()
    department_id = serializers.PrimaryKeyRelatedField(
        queryset=Department.objects.all(),
        source='department',
        write_only=True,
        required=False,
        allow_null=True
    )

    class Meta:
        model = DoctorProfile
        fields = (
            'id',
            'specialization',
            'experience_years',
            'qualification',
            'department',
            'department_id',
            'department_detail',
            'user_detail',
            'available_time',
            'is_approved',
            'average_rating',
            'review_count',
        )

    def _get_rating_stats(self, obj):
        cache_attr = '_cached_rating_stats'
        if not hasattr(obj, cache_attr):
            agg = obj.feedbacks.aggregate(avg=Avg('rating'), cnt=Count('id'))
            setattr(obj, cache_attr, agg)
        return getattr(obj, cache_attr)

    def get_average_rating(self, obj):
        avg = self._get_rating_stats(obj).get('avg')
        return round(float(avg), 1) if avg is not None else None

    def get_review_count(self, obj):
        return self._get_rating_stats(obj).get('cnt') or 0

    def get_user_detail(self, obj):
        if not hasattr(obj, 'user') or obj.user is None:
            return None
        return {
            'id': obj.user.id,
            'email': obj.user.email,
            'full_name': obj.user.full_name,
        }


class DoctorProfileUpdateSerializer(serializers.ModelSerializer):
    """The fields a doctor may change on their own profile."""

    class Meta:
        model = DoctorProfile
        fields = ('specialization', 'qualification', 'experience_years', 'available_time')


class PatientRegisterSerializer(RegistrationChecksMixin, serializers.ModelSerializer):
    name = serializers.CharField(source='full_name', max_length=255, write_only=True)
    phone = serializers.CharField(max_length=20, write_only=True, required=False, allow_blank=True)
    date_of_birth = serializers.DateField(write_only=True, required=False, allow_null=True)
    gender = serializers.CharField(max_length=20, write_only=True, required=False, allow_blank=True)

    class Meta:
        model = User
        fields = ('id', 'email', 'name', 'password', 'phone', 'date_of_birth', 'gender')
        extra_kwargs = {
            'password': {'write_only': True},
        }

    def validate_date_of_birth(self, value):
        return validate_birth_date(value)

    def create(self, validated_data):
        phone = validated_data.pop('phone', '')
        date_of_birth = validated_data.pop('date_of_birth', None)
        gender = validated_data.pop('gender', '')
        
        with transaction.atomic():
            user = User.objects.create_user(
                email=validated_data['email'],
                password=validated_data['password'],
                full_name=validated_data.get('full_name', ''),
                role='patient'
            )
            PatientProfile.objects.create(
                user=user,
                phone=phone,
                date_of_birth=date_of_birth,
                gender=gender
            )
        return user


class DoctorRegisterSerializer(RegistrationChecksMixin, serializers.ModelSerializer):
    name = serializers.CharField(source='full_name', max_length=255, write_only=True)
    specialization = serializers.CharField(max_length=100, write_only=True)
    experience_years = serializers.IntegerField(min_value=0, write_only=True, default=0)
    qualification = serializers.CharField(max_length=255, write_only=True)
    department = serializers.PrimaryKeyRelatedField(
        queryset=Department.objects.all(),
        write_only=True,
        required=False,
        allow_null=True
    )
    available_time = serializers.CharField(max_length=255, write_only=True, required=False, default='Mon-Sat, 9AM-5PM')

    class Meta:
        model = User
        fields = ('id', 'email', 'name', 'password', 'specialization', 'experience_years', 'qualification', 'department', 'available_time')
        extra_kwargs = {
            'password': {'write_only': True},
        }

    def create(self, validated_data):
        specialization = validated_data.pop('specialization')
        experience_years = validated_data.pop('experience_years', 0)
        qualification = validated_data.pop('qualification')
        department = validated_data.pop('department', None)
        available_time = validated_data.pop('available_time', 'Mon-Sat, 9AM-5PM')

        with transaction.atomic():
            user = User.objects.create_user(
                email=validated_data['email'],
                password=validated_data['password'],
                full_name=validated_data.get('full_name', ''),
                role='doctor',
                is_active=True
            )
            DoctorProfile.objects.create(
                user=user,
                specialization=specialization,
                experience_years=experience_years,
                qualification=qualification,
                department=department,
                available_time=available_time,
                is_approved=False
            )
        return user


class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token['email'] = user.email
        token['full_name'] = user.full_name
        token['role'] = user.role

        if user.role == 'doctor' and hasattr(user, 'doctor_profile'):
            token['is_approved'] = user.doctor_profile.is_approved
        else:
            token['is_approved'] = True

        return token

    def validate(self, attrs):
        # Older accounts may be stored with capital letters, so match in any case.
        email = attrs[self.username_field].strip()
        matches = list(User.objects.filter(email__iexact=email)[:2])
        if len(matches) == 1:
            email = matches[0].email
        attrs[self.username_field] = email

        data = super().validate(attrs)
        data['user'] = UserMeSerializer(self.user).data
        return data


def validate_photo(value):
    """The browser shrinks the photo first, so a large value is a mistake."""
    if value == '':
        return value
    match = re.fullmatch(r'data:image/(?:jpeg|png|webp);base64,([A-Za-z0-9+/]+={0,2})', str(value))
    if not match:
        raise serializers.ValidationError('The photo must be a JPG, PNG or WEBP image.')
    if len(value) > MAX_PHOTO_LENGTH:
        raise serializers.ValidationError('The photo is too large.')
    return value


class UserMeSerializer(serializers.ModelSerializer):
    preferences = serializers.SerializerMethodField()
    patient_profile = PatientProfileSerializer(read_only=True)
    doctor_profile = DoctorProfileSerializer(read_only=True)

    class Meta:
        model = User
        fields = ('id', 'email', 'full_name', 'role', 'is_active', 'created_at', 'patient_profile', 'doctor_profile',
                  'preferences', 'photo')

    def get_preferences(self, obj):
        return get_preferences(obj)
