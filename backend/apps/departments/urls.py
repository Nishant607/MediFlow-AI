from django.urls import path
from apps.departments.views import DepartmentListView, EmergencyContactListView, HospitalSettingsView

urlpatterns = [
    path('', DepartmentListView.as_view(), name='department-list'),
    path('hospital-settings/', HospitalSettingsView.as_view(), name='hospital-settings'),
    path('emergency-contacts/', EmergencyContactListView.as_view(), name='emergency-contact-list'),
]
