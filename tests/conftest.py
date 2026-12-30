import pytest

from googlyguru import models


@pytest.fixture(autouse=True)
def no_backoff(monkeypatch: pytest.MonkeyPatch) -> None:
    """Retries are instant and each test starts with no tokens spent."""
    monkeypatch.setattr(models, "BACKOFF", (0, 0, 0))
    monkeypatch.delenv("DAILY_TOKEN_CAP", raising=False)
    models._spent.clear()
