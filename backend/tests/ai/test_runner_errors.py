"""Messaggi d'errore dell'AI leggibili anche con molti collegamenti (trovato nella prova reale della Fase 4)."""

from searchjob.ai.runner import AllModelsFailed


def test_all_models_failed_message_is_short() -> None:
    reasons = [f"PC di casa {i}/qwen3:14b: Impossibile raggiungere il servizio" for i in range(40)]
    exc = AllModelsFailed(reasons)
    text = str(exc)
    assert text.count("Impossibile") == 3 and "altri 37" in text and len(text) < 400
    assert exc.reasons == reasons  # l'elenco completo resta disponibile
    assert str(AllModelsFailed(["unico motivo"])) == "unico motivo"
    assert str(AllModelsFailed(["stesso", "stesso", "stesso"])) == "stesso"
