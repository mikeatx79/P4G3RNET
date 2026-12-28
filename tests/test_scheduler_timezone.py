from datetime import timezone
from types import SimpleNamespace
from pagerbbs import scheduler


def test_missing_zoneinfo(monkeypatch):
    def unavailable(_zone):
        raise LookupError("missing timezone database")
    monkeypatch.setattr(scheduler, "ZoneInfo", unavailable)
    app = SimpleNamespace(config=SimpleNamespace(maintenance=SimpleNamespace(timezone="America/Chicago")))
    assert scheduler._tz(app) is timezone.utc
