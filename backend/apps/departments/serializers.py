from rest_framework import serializers
from .models import EmergencyContact, HospitalSettings


class EmergencyContactSerializer(serializers.ModelSerializer):
    class Meta:
        model = EmergencyContact
        fields = ('id', 'name', 'contact_type', 'phone_number', 'description')


class HospitalSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = HospitalSettings
        fields = ('name', 'emergency_phone', 'reception_phone', 'support_email', 'address', 'operating_hours')
