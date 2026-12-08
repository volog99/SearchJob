"""Indirizzo della pagina di accesso scritto dall'utente: niente nome utente o password davanti all'host
(`https://ditta.it@evil.com` apre evil.com), all'avvio e in «Correggi a mano». Dati finti."""

import pytest
from pydantic import BaseModel, ValidationError

from searchjob.api.routes.sources_learn import LearnStartIn
from searchjob.api.routes.sources_learn_ctl import LearnCorrectIn

MODELS = [LearnStartIn, LearnCorrectIn]


@pytest.mark.parametrize("model", MODELS)
@pytest.mark.parametrize("url", ["https://ditta-finta.it@evil.example/accedi", "https://utente:segreto@ditta-finta.it/",
                                 "https://:segreto@ditta-finta.it/", "https://", "javascript:alert(1)"])
def test_login_url_without_userinfo(model: type[BaseModel], url: str) -> None:
    with pytest.raises(ValidationError):
        model(login_url=url)


@pytest.mark.parametrize("model", MODELS)
def test_login_url_with_at_in_the_path_is_fine(model: type[BaseModel]) -> None:
    ok = "https://ditta-finta.it/accedi?mail=a@b.example"
    assert model(login_url=ok).login_url == ok  # type: ignore[attr-defined]
    assert model(login_url="").login_url is None  # type: ignore[attr-defined]
