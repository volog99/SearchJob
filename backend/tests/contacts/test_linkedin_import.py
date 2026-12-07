"""Connessioni di LinkedIn nella rubrica (spec funzioni §2.1, scelta 2b): validità, doppioni, rimozione in blocco.
Solo dati finti."""

import uuid
from collections.abc import Generator

import pytest
from sqlmodel import Session, select

from searchjob.contacts.linkedin_import import (
    count_in_scope,
    import_connections,
    network_size,
    remove_network,
)
from searchjob.contacts.models import Contact, ContactLink
from searchjob.contacts.service import (
    ContactIn,
    LinkIn,
    contact_known,
    find_linkedin,
    is_valid,
    normalize_linkedin_url,
    upsert_contact,
)
from searchjob.jobs.models import Job
from searchjob.models import User
from searchjob.profiles.imports.linkedin_connections import LinkedInConnection as Row
from searchjob.profiles.models import Profile


@pytest.fixture
def profile(db: Session) -> Generator[Profile]:
    owner = db.exec(select(User)).first()
    assert owner is not None
    p = Profile(owner_id=owner.id, name=f"Rete {uuid.uuid4().hex[:12]}")
    db.add(p)
    db.commit()
    yield p


def _contacts(db: Session, profile: Profile) -> list[Contact]:
    return list(db.exec(select(Contact).where(Contact.profile_id == profile.id).order_by(Contact.name)))


GIULIA = Row(first_name="Giulia", last_name="Verdi", url="https://it.linkedin.com/in/Giulia-Verdi-Finta/?trk=x",
             company="Ditta Finta Srl", position="Magazziniera")


def test_validity_depends_on_the_origin() -> None:
    assert is_valid({"linkedin_url": "https://www.linkedin.com/in/x"}, "linkedin")
    assert is_valid({"name": "Giulia Verdi", "company_name": "Ditta"}, "linkedin")
    assert not is_valid({"name": "Giulia Verdi"}, "linkedin")  # profilo vuoto: niente URL né azienda
    assert not is_valid({"name": "Giulia Verdi", "company_name": "Ditta"}, "manuale")  # le altre: email o telefono
    assert is_valid({"phone": "+393331112233"}, "manuale")


def test_other_origins_still_need_email_or_phone(db: Session, profile: Profile) -> None:
    with pytest.raises(ValueError, match="email o un telefono"):
        upsert_contact(db, profile.id, ContactIn(name="Giulia Verdi", company_name="Ditta",
                                                 linkedin_url="https://www.linkedin.com/in/gv"), LinkIn(origin="manuale"))


def test_url_is_normalized() -> None:
    assert normalize_linkedin_url(GIULIA.url) == "https://www.linkedin.com/in/giulia-verdi-finta"
    assert normalize_linkedin_url("linkedin.com/in/abc/") == "https://www.linkedin.com/in/abc"
    assert normalize_linkedin_url("https://esempio.it/profilo") == "https://esempio.it/profilo"
    assert normalize_linkedin_url("  ") is None


def test_connections_without_email_or_phone_are_imported_hidden_and_permanent(db: Session, profile: Profile) -> None:
    summary = import_connections(db, profile.id, [GIULIA, Row(first_name="Paolo", last_name="Neri",
                                                              company="Altra Finta")], "all")
    assert (summary.created, summary.merged, summary.skipped) == (2, 0, 0)
    giulia, paolo = _contacts(db, profile)
    assert giulia.origin == "linkedin" and giulia.email is None and giulia.phone is None
    assert giulia.role == "Magazziniera" and giulia.expires_at is None
    assert giulia.linkedin_url == "https://www.linkedin.com/in/giulia-verdi-finta"
    assert paolo.name == "Paolo Neri" and paolo.linkedin_url is None
    links = db.exec(select(ContactLink).where(ContactLink.contact_id == giulia.id)).all()
    assert [link.origin for link in links] == ["linkedin"]


def test_empty_rows_are_skipped_and_counted(db: Session, profile: Profile) -> None:
    rows = [Row(), Row(first_name="Solo", last_name="Nome"), Row(company="Azienda senza nome")]
    summary = import_connections(db, profile.id, rows, "all")
    assert (summary.created, summary.merged, summary.skipped) == (0, 0, 3)
    assert _contacts(db, profile) == []
    assert import_connections(db, profile.id, [], "all").created == 0  # file senza righe


def test_duplicates_by_url_email_or_name_and_company(db: Session, profile: Profile) -> None:
    manual = upsert_contact(db, profile.id, ContactIn(name="Paolo Neri", email="paolo@finto.it"), LinkIn(origin="manuale"))
    rows = [GIULIA, GIULIA.model_copy(update={"url": "https://www.linkedin.com/in/giulia-verdi-finta/"}),
            Row(first_name="Paolo", last_name="Neri", email="PAOLO@finto.it", company="Altra Finta", position="Capo"),
            Row(first_name="Anna", last_name="Bianchi", company="Ditta Uno"),
            Row(first_name="anna", last_name="bianchi", company="DITTA UNO S.R.L.", position="Buyer")]
    summary = import_connections(db, profile.id, rows, "all")
    assert (summary.created, summary.merged, summary.skipped) == (2, 3, 0)
    db.refresh(manual)
    # nato altrove: l'import non lo riempie, «Rimuovi la rete LinkedIn» non avrebbe nulla da togliergli
    assert manual.origin == "manuale" and manual.company_name is None and manual.role is None
    assert manual.email == "paolo@finto.it"
    anna = find_linkedin(db, profile.id, url=None, email=None, name="Anna Bianchi", company="Ditta Uno")
    assert anna is not None and anna.role == "Buyer"
    again = import_connections(db, profile.id, rows, "all")  # secondo import dello stesso file: nessun doppione
    assert again.created == 0 and len(_contacts(db, profile)) == 3


def test_scope_known_companies_keeps_only_companies_of_jobs(db: Session, profile: Profile) -> None:
    db.add(Job(profile_id=profile.id, status="pronto", data={"title": "Magazziniere", "company": "Ditta Finta S.p.A."}))
    db.commit()
    rows = [GIULIA, Row(first_name="Paolo", last_name="Neri", company="Altra Finta"), Row(first_name="Vuota")]
    assert count_in_scope(db, profile.id, rows) == 1  # numero per l'anteprima
    summary = import_connections(db, profile.id, rows, "known_companies")
    # fuori ambito contato a parte: non è una riga «scartata» perché vuota
    assert (summary.created, summary.skipped, summary.out_of_scope) == (1, 1, 1)
    assert [c.name for c in _contacts(db, profile)] == ["Giulia Verdi"]
    assert network_size(db, profile.id) == 1


def test_known_companies_include_spontaneous_applications_and_empty_jobs(db: Session, profile: Profile) -> None:
    from searchjob.companies.models import Company, Outreach

    company = Company(profile_id=profile.id, name="Altra Finta")
    db.add_all([company, Job(profile_id=profile.id, status="pronto", data=None)])  # annuncio senza dati: niente errore
    db.commit()
    db.add(Outreach(company_id=company.id, profile_id=profile.id))
    db.commit()
    rows = [GIULIA, Row(first_name="Paolo", last_name="Neri", company="Altra Finta Srl")]
    assert count_in_scope(db, profile.id, rows) == 1  # la candidatura spontanea conta come azienda nota


def test_big_import_writes_in_batches(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    """Migliaia di righe: nessuna scrittura per riga (errore del revisore), commit a lotti."""
    from sqlalchemy import event

    from searchjob.contacts import linkedin_import

    monkeypatch.setattr(linkedin_import, "BATCH", 100)
    rows = [Row(first_name=f"Nome{i}", last_name="Finto", url=f"https://www.linkedin.com/in/finto-{i}")
            for i in range(300)]
    seen: list[str] = []
    bind = db.get_bind()
    listener = lambda *a, **k: seen.append(a[2])  # noqa: E731

    event.listen(bind, "before_cursor_execute", listener)
    try:
        summary = import_connections(db, profile.id, rows, "all")
    finally:
        event.remove(bind, "before_cursor_execute", listener)
    assert summary.created == 300 and network_size(db, profile.id) == 300
    inserts = [s for s in seen if s.lstrip().upper().startswith("INSERT")]
    assert len(inserts) <= 20, len(inserts)  # due tabelle per lotto, non 600 righe una a una


def test_second_import_does_not_reload_contacts_one_by_one(db: Session, profile: Profile,
                                                          monkeypatch: pytest.MonkeyPatch) -> None:
    """Dopo il commit di un lotto i contatti dell'indice non scadono: niente SELECT per riga."""
    from sqlalchemy import event

    from searchjob.contacts import linkedin_import

    monkeypatch.setattr(linkedin_import, "BATCH", 20)
    rows = [Row(first_name=f"Nome{i}", last_name="Finto", url=f"https://www.linkedin.com/in/due-{i}")
            for i in range(100)]
    import_connections(db, profile.id, rows, "all")
    profile_id, before = profile.id, db.expire_on_commit
    seen: list[str] = []
    bind = db.get_bind()
    listener = lambda *a, **k: seen.append(a[2])  # noqa: E731

    event.listen(bind, "before_cursor_execute", listener)
    try:
        summary = import_connections(db, profile_id, rows, "all")
    finally:
        event.remove(bind, "before_cursor_execute", listener)
    assert summary.merged == 100 and db.expire_on_commit == before
    selects = [s for s in seen if s.lstrip().upper().startswith("SELECT")]
    assert len(selects) <= 5, len(selects)


def test_contact_known_has_the_url_without_scheme_and_www() -> None:
    known = contact_known("Giulia Verdi", url="https://www.linkedin.com/in/gv-finta/")
    assert known["contatto_url_breve"] == "linkedin.com/in/gv-finta"
    assert "contatto_url_breve" not in contact_known("Giulia Verdi")


def test_a_network_contact_reached_from_elsewhere_becomes_visible(db: Session, profile: Profile) -> None:
    import_connections(db, profile.id, [Row(first_name="Paolo", last_name="Neri", email="paolo@finto.it",
                                            company="Altra Finta")], "all")
    assert network_size(db, profile.id) == 1
    contact = upsert_contact(db, profile.id, ContactIn(email="paolo@finto.it", phone="333 1112233"),
                             LinkIn(origin="annuncio"))
    assert contact.origin == "manuale" and network_size(db, profile.id) == 0  # come per l'unione
    import_connections(db, profile.id, [GIULIA], "all")
    again = upsert_contact(db, profile.id, ContactIn(name="Giulia Verdi", email="g@finto.it"), None)
    assert again.origin == "manuale"  # contatto nuovo (nessuna email in comune): di serie «manuale»


def test_do_not_contact_survives_a_new_import(db: Session, profile: Profile) -> None:
    import_connections(db, profile.id, [GIULIA], "all")
    [giulia] = _contacts(db, profile)
    giulia.status = "do_not_contact"
    db.add(giulia)
    db.commit()
    import_connections(db, profile.id, [GIULIA], "all")
    db.refresh(giulia)
    assert giulia.status == "do_not_contact"


def test_remove_network_deletes_only_the_linkedin_contacts(db: Session, profile: Profile) -> None:
    manual = upsert_contact(db, profile.id, ContactIn(name="Paolo Neri", email="paolo@finto.it"), LinkIn(origin="manuale"))
    import_connections(db, profile.id, [GIULIA, Row(first_name="Paolo", last_name="Neri", email="paolo@finto.it",
                                             url="https://www.linkedin.com/in/pn-finto", company="Altra Finta",
                                             position="Capo")], "all")
    assert remove_network(db, profile.id) == 1
    assert [c.id for c in _contacts(db, profile)] == [manual.id]  # il contatto a mano resta
    db.refresh(manual)
    assert (manual.role, manual.company_name, manual.linkedin_url) == (None, None, None)
    origins = db.exec(select(ContactLink.origin).where(ContactLink.contact_id == manual.id)).all()
    assert "linkedin" not in origins  # ma perde il segno della rete


def test_remove_network_touches_only_its_profile(db: Session, profile: Profile) -> None:
    other = Profile(owner_id=profile.owner_id, name=f"Altro {uuid.uuid4().hex[:12]}")
    db.add(other)
    db.commit()
    import_connections(db, other.id, [GIULIA], "all")
    assert remove_network(db, profile.id) == 0
    assert len(_contacts(db, other)) == 1
