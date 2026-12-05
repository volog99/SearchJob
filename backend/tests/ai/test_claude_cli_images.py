"""Abbonamento Claude con le immagini (decisione del capo, 05/12/2026): `claude -p --input-format stream-json` riceve
un messaggio utente con i blocchi `image` (formato dell'API Messages). Solo processo finto, mai il vero `claude`.

La privacy non cambia: decide `privacy/destination.py` (l'abbonamento è cloud), non il provider."""

import base64
import json
import subprocess
import uuid
from typing import Any

import pytest

from searchjob.ai import runner
from searchjob.ai.catalog import load_catalog
from searchjob.ai.models import ProviderConnection
from searchjob.ai.providers import claude_cli
from searchjob.ai.providers.base import ProviderError
from searchjob.ai.providers.claude_cli import ISOLATION, ClaudeCliProvider
from searchjob.privacy.destination import Consent, Data
from tests.ai.test_claude_cli import OK_JSON, FakeRun
from tests.ai.test_runner import env  # noqa: F401  (fixture condivisa)

JPEG = b"\xff\xd8jpeg-finto-abbonamento"
B64 = base64.b64encode(JPEG).decode()
URL = "data:image/jpeg;base64," + B64
IMAGE_MSG = [{"role": "user", "content": [{"type": "text", "text": "{\"testo_ocr\": \"locandina\"}"},
                                          {"type": "image_url", "image_url": {"url": URL}}]}]
MRZ = "C<ITACA00000AA0<<<<<<<<<<<<<<<\n8001014M3001019ITA<<<<<<<<<<<0\nBIANCHI<<MARCO<<<<<<<<<<<<<<<<"
IDENTITY_TEXT = f"CARTA DI IDENTITA\nCognome Bianchi nome Marco\n{MRZ}"


def _stream(result: dict[str, Any]) -> str:
    """Uscita di `--output-format stream-json`: una riga JSON per evento, l'ultima è il risultato."""
    events = [{"type": "system", "subtype": "init", "model": "finto"},
              {"type": "assistant", "message": {"content": [{"type": "text", "text": "..."}]}},
              {"type": "result", "subtype": "success", **result}]
    return "\n".join(json.dumps(e) for e in events) + "\n"


STREAM_OK = _stream({"is_error": False, "result": '{"risposta": "ok"}',
                     "usage": {"input_tokens": 20, "cache_read_input_tokens": 4, "output_tokens": 3}})


class TransportRun(FakeRun):
    """Risponde nel formato chiesto: stream-json con le immagini, json con il solo testo."""

    def __init__(self, stream: str = STREAM_OK, text: str = OK_JSON) -> None:
        super().__init__()
        self.stream, self.text = stream, text

    def __call__(self, args: list[str], stdin: str | None, timeout: float,
                 cwd: str) -> subprocess.CompletedProcess[str]:
        self.stdout = self.stream if "--input-format" in args else self.text
        return super().__call__(args, stdin, timeout, cwd)


@pytest.fixture()
def proc(monkeypatch: pytest.MonkeyPatch) -> TransportRun:
    run = TransportRun()
    monkeypatch.setattr(claude_cli.shutil, "which", lambda name: "/finto/bin/claude" if name == "claude" else None)
    monkeypatch.setattr(claude_cli, "_execute", run)
    return run


def _lines(stdin: str) -> list[dict[str, Any]]:
    return [json.loads(line) for line in stdin.splitlines() if line.strip()]


def _sent_images(run: TransportRun) -> list[bytes]:
    out = []
    for call in run.calls:
        if "--input-format" not in call["args"]:
            continue
        for line in _lines(call["input"]):
            out += [base64.b64decode(p["source"]["data"]) for p in line["message"]["content"] if p["type"] == "image"]
    return out


# --- adattatore ---

def test_subscription_accepts_images_and_catalog_models_have_vision() -> None:
    assert ClaudeCliProvider().accepts_images is True
    models = [m for m in load_catalog() if m.provider == claude_cli.NAME]
    assert {m.id for m in models} == {"opus", "sonnet", "haiku"} and all(m.vision for m in models)


def test_images_go_as_stream_json_with_the_same_isolation(proc: TransportRun) -> None:
    out = ClaudeCliProvider().complete(IMAGE_MSG, model="haiku", system="Leggi la locandina.")
    args = proc.calls[0]["args"]
    assert args[1] == "-p" and args[args.index("--input-format") + 1] == "stream-json"
    assert args[args.index("--output-format") + 1] == "stream-json" and "--verbose" in args  # richiesti dal programma
    assert args[args.index("--tools") + 1] == "" and args[args.index("--model") + 1] == "haiku"
    assert all(flag in args for flag in ISOLATION) and "--bare" not in args
    assert args[args.index("--system-prompt") + 1] == claude_cli.SYSTEM
    assert all(B64 not in a for a in args)  # l'immagine va su stdin, mai negli argomenti
    [line] = _lines(proc.calls[0]["input"])
    assert line["type"] == "user" and line["message"]["role"] == "user"
    text, image = line["message"]["content"]
    assert text["type"] == "text" and "Leggi la locandina." in text["text"] and '"testo_ocr": "locandina"' in text["text"]
    assert B64 not in text["text"] and "[immagine 1]" in text["text"]
    assert image == {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": B64}}
    assert "image_url" not in proc.calls[0]["input"]
    assert out.text == '{"risposta": "ok"}' and (out.usage.input_tokens, out.usage.output_tokens) == (24, 3)
    assert IMAGE_MSG[0]["content"][1]["type"] == "image_url"  # il messaggio del chiamante non cambia


def test_follow_up_turns_stay_in_the_one_message_with_the_image(proc: TransportRun) -> None:
    msgs = [*IMAGE_MSG, {"role": "assistant", "content": "non json"}, {"role": "user", "content": "Solo JSON."}]
    ClaudeCliProvider().complete(msgs, model="haiku")
    [line] = _lines(proc.calls[0]["input"])
    text = line["message"]["content"][0]["text"]
    assert "## Assistente\nnon json" in text and text.endswith("## Utente\nSolo JSON.")
    assert len(_sent_images(proc)) == 1


def test_text_only_keeps_the_plain_transport(proc: TransportRun) -> None:
    ClaudeCliProvider().complete([{"role": "user", "content": "solo testo"}], model="haiku")
    args = proc.calls[0]["args"]
    assert "--input-format" not in args and "--verbose" not in args
    assert args[args.index("--output-format") + 1] == "json" and "solo testo" in proc.calls[0]["input"]


def test_image_that_is_not_inline_never_starts_the_program(proc: TransportRun) -> None:
    msgs = [{"role": "user", "content": [{"type": "image_url", "image_url": {"url": "file:///etc/passwd"}}]}]
    with pytest.raises(ProviderError) as exc:
        ClaudeCliProvider().complete(msgs, model="haiku")
    assert exc.value.kind == "bad_request" and proc.calls == []


@pytest.mark.parametrize("stdout", ["", _stream({"is_error": False}).split("\n", 1)[0], "non json\n",
                                    _stream({"is_error": False, "result": 5})])
def test_stream_without_a_readable_result_is_bad_request(proc: TransportRun, stdout: str) -> None:
    proc.stream = stdout
    with pytest.raises(ProviderError) as exc:
        ClaudeCliProvider().complete(IMAGE_MSG, model="haiku")
    assert exc.value.kind == "bad_request" and "Traceback" not in str(exc.value)


def test_stream_reads_the_result_event_even_if_others_follow(proc: TransportRun) -> None:
    proc.stream = STREAM_OK + json.dumps({"type": "system", "subtype": "status", "result": "non questo"}) + "\n"
    assert ClaudeCliProvider().complete(IMAGE_MSG, model="haiku").text == '{"risposta": "ok"}'


def test_stream_failure_without_result_is_classified_from_the_other_events(proc: TransportRun) -> None:
    events = [{"type": "system", "subtype": "init"},
              {"type": "assistant", "message": {"content": [{"type": "text", "text": "Not logged in · segreto-123"}]}}]
    proc.stream, proc.returncode = "\n".join(json.dumps(e) for e in events) + "\n", 1
    with pytest.raises(ProviderError) as exc:
        ClaudeCliProvider().complete(IMAGE_MSG, model="haiku")
    assert exc.value.kind == "auth" and "segreto-123" not in str(exc.value)


def test_stream_error_hides_the_program_output(proc: TransportRun) -> None:
    proc.stream = _stream({"is_error": True, "result": "Not logged in · segreto-finto-123"})
    with pytest.raises(ProviderError) as exc:
        ClaudeCliProvider().complete(IMAGE_MSG, model="haiku")
    assert exc.value.kind == "auth" and "segreto-finto-123" not in str(exc.value)


# --- privacy: l'abbonamento è cloud, la regola è quella degli altri cloud (decide privacy/destination.py) ---

@pytest.fixture()
def abbo(env, proc: TransportRun):  # type: ignore[no-untyped-def]  # noqa: F811
    db = env["db"]
    conn = ProviderConnection(kind="abbonamento", provider=claude_cli.NAME, label="abbo",
                              owner_id=env["profile"].owner_id)
    db.add(conn)
    db.commit()
    env["fakes"]["abbo"] = ClaudeCliProvider()
    return proc


def _call(env, payload, **kw):  # type: ignore[no-untyped-def]  # noqa: F811
    return runner.run_role("prova", payload, profile_id=env["profile"].id, session=env["db"], **kw)


def test_identity_image_without_consent_never_starts_the_program(env, abbo: TransportRun) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    with pytest.raises(runner.ConsentRequired) as exc:
        _call(env, {"testo_ocr": IDENTITY_TEXT}, images=[JPEG], data=Data.IDENTITY_IMAGE, document_id=uuid.uuid4())
    assert abbo.calls == [] and exc.value.ask == "identita"


def test_identity_image_with_only_the_identity_consent_sends_text_only(env, abbo: TransportRun) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    doc = uuid.uuid4()
    _call(env, {"testo_ocr": IDENTITY_TEXT}, images=[JPEG], data=Data.IDENTITY_IMAGE, document_id=doc,
          consents=(Consent("identita", doc),))
    assert len(abbo.calls) == 1 and _sent_images(abbo) == [] and "--input-format" not in abbo.calls[0]["args"]
    assert "<<" not in abbo.calls[0]["input"] and "Bianchi" not in abbo.calls[0]["input"]


def test_identity_image_with_both_consents_sends_the_image(env, abbo: TransportRun) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    doc = uuid.uuid4()
    _call(env, {"testo_ocr": IDENTITY_TEXT}, images=[JPEG], data=Data.IDENTITY_IMAGE, document_id=doc,
          consents=(Consent("identita", doc), Consent("immagine", doc)))
    assert _sent_images(abbo) == [JPEG]
    assert "<<" not in abbo.calls[0]["input"] and "Bianchi" not in abbo.calls[0]["input"]


def test_personal_image_without_consent_goes_as_text_only(env, abbo: TransportRun) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    _call(env, {"testo_ocr": "Attestato di Marco Bianchi"}, images=[JPEG], data=Data.PERSONAL_IMAGE)
    assert abbo.calls and _sent_images(abbo) == [] and "Bianchi" not in abbo.calls[0]["input"]


def test_public_image_is_sent_with_masked_text(env, abbo: TransportRun) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    _call(env, {"testo_ocr": "Cercasi cuoco, scrivere a Marco Bianchi"}, images=[JPEG], data=Data.PUBLIC_IMAGE)
    assert _sent_images(abbo) == [JPEG] and "Bianchi" not in abbo.calls[0]["input"]


def test_empty_profile_does_not_break_an_image_call(env, abbo: TransportRun) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    env["profile"].sheet = {}
    env["db"].add(env["profile"])
    env["db"].commit()
    assert _call(env, {"testo_ocr": ""}, images=[JPEG], data=Data.PUBLIC_IMAGE) == {"risposta": "ok"}
    assert _sent_images(abbo) == [JPEG]
