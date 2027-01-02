from django.db import transaction
from django.db.models.signals import post_delete
from django.dispatch import receiver

from apps.ai_assistant.models import KnowledgeDocument
from apps.medical_records.models import MedicalReport


@receiver(post_delete, sender=MedicalReport)
@receiver(post_delete, sender=KnowledgeDocument)
def delete_stored_file(sender, instance, **kwargs):
    """Django leaves the file behind when its record is deleted."""
    name, storage = instance.file.name, instance.file.storage
    if name:
        transaction.on_commit(lambda: storage.delete(name))
