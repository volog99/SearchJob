"""Indirizzo della pagina di accesso scritto dall'utente: niente nome utente o password davanti all'host
(`https://ditta.it@evil.com` apre evil.com). Dati finti."""

import pytest
from pydantic import ValidationError

from searchjob.api.routes.sources_learn import LearnStartIn


@pytest.mark.parametrize("url", ["https://ditta-finta.it@evil.example/accedi", "https://utente:segreto@ditta-finta.it/",
                                 "https://:segreto@ditta-finta.it/", "https://", "javascript:alert(1)"])
def test_login_url_without_userinfo(url: str) -> None:
    with pytest.raises(ValidationError):
        LearnStartIn(login_url=url)


def test_login_url_with_at_in_the_path_is_fine() -> None:
    assert LearnStartIn(login_url="https://ditta-finta.it/accedi?mail=a@b.example").login_url
    assert LearnStartIn(login_url="").login_url is None
