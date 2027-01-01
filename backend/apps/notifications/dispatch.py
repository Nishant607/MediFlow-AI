import logging

from django.conf import settings
from django.db import transaction

logger = logging.getLogger(__name__)


def notify_after_commit(task, *args):
    """
    Runs a notification task once the current transaction has committed.
    A notification problem is logged and never breaks the user's action.
    """
    def _send():
        try:
            task.delay(*args)
        except Exception:
            logger.exception("Could not dispatch %s", task.name)
            if settings.CELERY_TASK_ALWAYS_EAGER:
                return  # The task itself failed; running it again could send duplicates.
            try:
                task(*args)  # The broker is unreachable, so run it here instead.
            except Exception:
                logger.exception("%s failed", task.name)

    transaction.on_commit(_send)
