"""Nuove regole anti-truffa (spec Annunci affidabili §2), da YAML, senza AI."""

import pytest

from searchjob.jobs import scam
from searchjob.jobs.models import JobPosting


def _flags(text: str, **kw: object) -> list[str]:
    return scam.scam_signals(JobPosting(title="Addetto", company=kw.pop("company", "Acme Finta"),  # type: ignore[arg-type]
                                        description=text, **kw), text)  # type: ignore[arg-type]


@pytest.mark.parametrize(("text", "expected"), [
    ("Per sbloccare i guadagni serve una commissione di 50 euro in USDT sul tuo wallet", "criptovalute"),
    ("Scrivimi su WhatsApp al +44 7700 900123 per iniziare subito", "prefisso estero"),
    ("Salve, posso parlarle un attimo? Offriamo lavoro da casa", "task"),
])
def test_new_rules_positive(text: str, expected: str) -> None:
    assert any(expected in f.lower() for f in _flags(text)), _flags(text)


@pytest.mark.parametrize("text", [
    "Contattaci su WhatsApp al +39 333 1234567 per un colloquio in sede",
    "Magazziniere con esperienza, contratto CCNL logistica, sede a Bergamo",
    "Si richiede conoscenza delle criptovalute per il team blockchain (assunzione diretta)",
])
def test_new_rules_negative(text: str) -> None:
    assert not [f for f in _flags(text) if "criptovalute" in f.lower() or "prefisso estero" in f.lower()
                or "task" in f.lower()], _flags(text)


def test_brand_with_unofficial_domain() -> None:
    fake = _flags("Selezioniamo personale per Amazon, invia il CV", company="Amazon", apply_email="hr.amazon@gmail.com")
    real = _flags("Selezioniamo personale per Amazon, invia il CV", company="Amazon", apply_email="jobs@amazon.it")
    assert any("Amazon" in f and "dominio" in f for f in fake) and not any("dominio non ufficiale" in f for f in real)


@pytest.mark.parametrize(("domain", "suspicious"), [
    ("inps.it", False), ("servizi.inps.it", False), ("inps-it.com", True), ("inps.it.verifica.com", True),
    ("lavoro.gov.it", False), ("siisl.lavoro.gov.it", False), ("gmail.com", True),
])
def test_official_domains(domain: str, suspicious: bool) -> None:
    result = scam.official_domain_violation(domain, "Comunicazione INPS sul tuo Supporto Formazione e Lavoro")
    assert (result is not None) == suspicious
    assert scam.official_domain_violation("gmail.com", "Grazie per la candidatura") is None


def test_police_link_and_rules_from_yaml() -> None:
    assert scam.POLICE_LINK == "https://www.commissariatodips.it"
    rules = scam.scam_rules()
    assert rules["official_domains"]["INPS"] == ["inps.it"] and len(rules["patterns"]) >= 10


@pytest.mark.parametrize(("email", "flagged"), [
    ("selezione@dittafinta-lavoro.com", True),  # simile al sito ma diverso
    ("hr@dittafinta.it", False),  # stesso dominio del sito
    ("hr@jobs.dittafinta.it", False),  # sottodominio del sito
    ("cv@agenzia-selezione.it", False),  # agenzia: dominio estraneo, non simile
])
def test_lookalike_email_domain(email: str, flagged: bool) -> None:
    posting = JobPosting(title="Magazziniere", company="Ditta Finta S.r.l.", description="Turni",
                         url="https://www.dittafinta.it/lavora/1", apply_email=email)
    flags = scam.scam_signals(posting, "Turni")
    assert any("dominio simile" in f for f in flags) is flagged


def test_legit_ads_citing_institutions_or_brands_not_flagged() -> None:
    caf = _flags("Gestione pratiche INPS e rapporti con il Ministero del Lavoro", company="Studio Bianchi",
                 apply_email="cv@studiobianchi.it")
    partner = _flags("Autista per consegne Amazon, furgone aziendale", company="Logistica Rossi Srl",
                     apply_email="lavoro@logisticarossi.it")
    assert not [f for f in caf + partner if "Si presenta come" in f], caf + partner
    fake = _flags("Selezione per conto dell'ente", company="INPS Selezioni", apply_email="inps.lavoro@gmail.com")
    assert any("Si presenta come" in f for f in fake)


def test_company_subdomain_site_is_not_lookalike() -> None:
    flags = _flags("Operaio metalmeccanico", company="Brembo", url="https://careers.brembo.com/job/1",
                   apply_email="selezione@brembo.com")
    assert not [f for f in flags if "dominio simile" in f], flags
