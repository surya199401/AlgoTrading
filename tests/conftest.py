import pytest


@pytest.fixture(autouse=True)
def _no_stale_check(monkeypatch):
    """Tests use old synthetic candles, so the live 'stale data' guard is switched off here."""
    import trader.paper
    monkeypatch.setattr(trader.paper, "CHECK_STALE", False)
