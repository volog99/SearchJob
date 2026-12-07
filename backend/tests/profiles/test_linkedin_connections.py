"""Lettura di `Connections.csv` dell'archivio LinkedIn (spec funzioni §2.1). Solo dati finti."""

import io
import zipfile

import pytest

from searchjob.profiles.imports import UnsupportedImport
from searchjob.profiles.imports import linkedin_connections as lc
from searchjob.profiles.imports.linkedin_connections import read_connections

HEADER = "First Name,Last Name,URL,Email Address,Company,Position,Connected On\n"
NOTES = ('Notes:\n"When exporting your connection data, you may notice that some of the email addresses are '
         'missing. You will only see email addresses for connections who have allowed their connections to see '
         'or download their email address."\n\n')
ROWS = ("Giulia,Verdi,https://www.linkedin.com/in/giulia-verdi-finta,,Ditta Finta Srl,Magazziniera,05 Dec 2026\n"
        "Paolo,Neri,https://www.linkedin.com/in/paolo-neri-finto,paolo@finto.it,Altra Finta,Autista,1 Jan 2020\n")


def _zip(**files: str) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, text in files.items():
            z.writestr(name, text)
    return buf.getvalue()


def test_notes_before_the_header_are_skipped() -> None:
    rows = read_connections((NOTES + HEADER + ROWS).encode())
    assert [(r.first_name, r.last_name, r.company, r.position) for r in rows] == [
        ("Giulia", "Verdi", "Ditta Finta Srl", "Magazziniera"), ("Paolo", "Neri", "Altra Finta", "Autista")]
    assert rows[0].email is None and rows[1].email == "paolo@finto.it"
    assert rows[0].url == "https://www.linkedin.com/in/giulia-verdi-finta"
    assert rows[0].connected_on is not None and rows[0].connected_on.isoformat() == "2026-12-05"


def test_plain_csv_without_notes_and_inside_the_zip() -> None:
    assert len(read_connections((HEADER + ROWS).encode("utf-8-sig"))) == 2
    archive = _zip(**{"Basic_LinkedInDataExport/Connections.csv": NOTES + HEADER + ROWS, "Profile.csv": "x\n"})
    assert [r.last_name for r in read_connections(archive)] == ["Verdi", "Neri"]


def test_missing_columns_keep_name_and_url() -> None:
    """Dopo il 20/12 l'export potrebbe perdere azienda e ruolo: nome e URL restano."""
    rows = read_connections(b"First Name,Last Name,URL\nGiulia,Verdi,https://www.linkedin.com/in/gv-finta\n")
    assert rows[0].company is None and rows[0].position is None and rows[0].url
    assert lc.missing_columns(b"First Name,Last Name,URL\n") == ["Company", "Position", "Email Address"]


def test_dirty_rows_never_break_the_reading() -> None:
    text = HEADER + "Giulia,Verdi,,,,,,colonna,in,piu\n" + ",,,,,,\n" + "Anna,,,,,,data sbagliata\n"
    rows = read_connections(text.encode())
    assert [(r.first_name, r.connected_on) for r in rows] == [("Giulia", None), (None, None), ("Anna", None)]


def test_empty_or_foreign_files_are_refused_with_italian_text() -> None:
    for data in (b"", b"Nome,Cognome\nMario,Rossi\n", _zip(**{"Profile.csv": "First Name\n"}), b"PK\x03\x04rotto"):
        with pytest.raises(UnsupportedImport) as err:
            read_connections(data)
        assert "Connections.csv" in str(err.value) or "archivio" in str(err.value)
    assert read_connections(HEADER.encode()) == []  # solo l'intestazione: nessuna connessione, nessun errore


def test_profile_csv_is_not_a_list_of_connections() -> None:
    """Falso positivo: anche Profile.csv comincia con «First Name», ma è l'utente stesso."""
    profile = b"First Name,Last Name,Maiden Name,Address,Birth Date,Headline\nLuca,Finto,,,,Magazziniere\n"
    with pytest.raises(UnsupportedImport, match="Connections.csv"):
        read_connections(profile)


def test_big_file_is_read_up_to_the_cap(monkeypatch: pytest.MonkeyPatch) -> None:
    """Un file oltre 5 MB (il tetto dei CSV del profilo) si legge; oltre il tetto delle connessioni no."""
    row = "Giulia,Verdi,https://www.linkedin.com/in/gv-finta,," + "D" * 250 + ",Ruolo,05 Dec 2026\n"
    big = (HEADER + row * 22000).encode()
    assert len(big) > 5 * 1024 * 1024
    assert len(read_connections(big)) == 22000
    monkeypatch.setattr(lc, "MAX_BYTES", 1024)
    with pytest.raises(UnsupportedImport):
        read_connections(big)
    with pytest.raises(UnsupportedImport):  # anche dentro lo ZIP: si conta ciò che si decomprime
        read_connections(_zip(**{"Connections.csv": big.decode()}))
