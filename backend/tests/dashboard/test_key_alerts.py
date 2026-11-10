"""Avvisi delle chiavi in «Da fare oggi» (spec Verifica chiavi §6): non valida, quota esaurita, credito basso."""

import uuid

from searchjob.dashboard.keys import key_alerts
from searchjob.settings.keys import KeyBalance, KeyOut, KeyUsageOut, KeyUsagePeriod


def _key(label: str, **kw: object) -> KeyOut:
    base = {"id": uuid.uuid4(), "kind": "ai", "service": "openrouter", "service_name": "OpenRouter", "group": "ai",
            "label": label, "balance": KeyBalance(),
            "usage": KeyUsageOut(month=KeyUsagePeriod(), total=KeyUsagePeriod())}
    return KeyOut(**{**base, **kw})  # type: ignore[arg-type]


def test_alerts_for_invalid_quota_and_low_credit() -> None:
    rows = [_key("Buona", ok=True), _key("Rotta", ok=False, reason="Chiave non valida o senza permessi"),
            _key("Finita", ok=False, reason="Quota esaurita o limite raggiunto"),
            _key("Bassa", ok=True, balance=KeyBalance(value=1.5, unit="USD", low=True))]
    texts = [t.text for t in key_alerts(rows)]
    assert len(texts) == 3
    assert "«Rotta»" in texts[0] and "non funziona più" in texts[0] and "senza permessi" in texts[0]
    assert "Quota esaurita" in texts[1]
    assert "«Bassa»" in texts[2] and "credito" in texts[2].lower()
    assert all(t.kind == "chiave" and t.link == "/settings/chiavi" for t in key_alerts(rows))


def test_no_alerts_for_never_checked_or_unreachable() -> None:
    assert key_alerts([_key("Mai", ok=None), _key("Giù", ok=None, reason="Servizio non raggiungibile")]) == []
