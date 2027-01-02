from django.db import models


class StoredFile(models.Model):
    """An uploaded file kept in the database. See apps.storage.backend."""
    name = models.CharField(max_length=255, unique=True)
    content = models.BinaryField()
    size = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'{self.name} ({self.size} bytes)'
