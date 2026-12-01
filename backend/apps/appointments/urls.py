from django.urls import path
from apps.appointments.views import (
    AppointmentCreateView,
    MyAppointmentsView,
    DoctorScheduleView,
    CancelAppointmentView,
    DoctorPatientCountView,
    AdminAppointmentsListView,
    SubmitAppointmentFeedbackView,
    FeedbackListView,
    RespondFeedbackView,
)

urlpatterns = [
    path('', AppointmentCreateView.as_view(), name='appointment-create'),
    path('all/', AdminAppointmentsListView.as_view(), name='appointment-all'),
    path('mine/', MyAppointmentsView.as_view(), name='appointment-mine'),
    path('schedule/', DoctorScheduleView.as_view(), name='doctor-schedule'),
    path('my-patient-count/', DoctorPatientCountView.as_view(), name='doctor-patient-count'),
    path('<int:pk>/cancel/', CancelAppointmentView.as_view(), name='appointment-cancel'),
    path('<int:pk>/feedback/', SubmitAppointmentFeedbackView.as_view(), name='appointment-feedback-submit'),
    path('feedback/', FeedbackListView.as_view(), name='appointment-feedback-list'),
    path('feedback/<int:pk>/respond/', RespondFeedbackView.as_view(), name='appointment-feedback-respond'),
]
