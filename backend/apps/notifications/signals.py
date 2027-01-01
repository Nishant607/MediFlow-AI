from django.db.models.signals import post_init, post_save
from django.dispatch import receiver
from apps.appointments.models import Appointment
from apps.notifications.dispatch import notify_after_commit
from apps.notifications.tasks import (
    send_appointment_booked_notification,
    send_appointment_cancelled_notification
)

# This is the only place that sends booking and cancellation notifications.


@receiver(post_init, sender=Appointment)
def remember_loaded_status(sender, instance, **kwargs):
    # Read __dict__ so that a deferred field does not trigger a query.
    instance._previous_status = instance.__dict__.get('status')


@receiver(post_save, sender=Appointment)
def appointment_notification_dispatch(sender, instance, created, **kwargs):
    previous_status = instance._previous_status
    instance._previous_status = instance.status

    if created:
        if instance.status == 'SCHEDULED':
            notify_after_commit(send_appointment_booked_notification, instance.id)
    elif instance.status == 'CANCELLED' and previous_status != 'CANCELLED':
        notify_after_commit(send_appointment_cancelled_notification, instance.id)
