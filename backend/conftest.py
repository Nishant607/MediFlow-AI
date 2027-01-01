import pytest
from django.db import transaction


@pytest.fixture(autouse=True)
def run_on_commit_immediately(monkeypatch):
    """
    Tests run inside a transaction that is rolled back, so on_commit callbacks
    would never fire. Run them straight away, as they would after a real commit.
    """
    monkeypatch.setattr(transaction, 'on_commit', lambda func, using=None, robust=False: func())
