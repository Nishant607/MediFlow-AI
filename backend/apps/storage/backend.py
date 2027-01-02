from django.core.files.base import ContentFile
from django.core.files.storage import FileSystemStorage, Storage

from apps.storage.models import StoredFile


class DatabaseStorage(Storage):
    """
    Keeps uploads in the database, because the free hosting plan erases the server's disk on
    every restart. Files saved on disk by earlier versions can still be read.
    """

    def __init__(self):
        self._disk = FileSystemStorage()

    def _save(self, name, content):
        content.seek(0)
        data = content.read()
        StoredFile.objects.create(name=name, content=data, size=len(data))
        return name

    def _open(self, name, mode='rb'):
        stored = StoredFile.objects.filter(name=name).first()
        if stored is None:
            return self._disk.open(name, mode)
        return ContentFile(bytes(stored.content), name=name)

    def exists(self, name):
        return StoredFile.objects.filter(name=name).exists() or self._disk.exists(name)

    def delete(self, name):
        StoredFile.objects.filter(name=name).delete()
        self._disk.delete(name)

    def size(self, name):
        size = StoredFile.objects.filter(name=name).values_list('size', flat=True).first()
        return self._disk.size(name) if size is None else size

    def url(self, name):
        # Files are private: they are only served by API views that check permissions.
        return ''
