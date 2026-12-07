"""Fedeltà con la provenienza (spec 2026-12-07 §6.5, decisione tecnica di Carlo del 07/12/2026).

Il ruolo che scrive cita per ogni frase la voce della scheda (`Cited.ref`); qui si verificano nomi, numeri, date,
ruoli e competenze solo nella voce citata. Una frase senza riferimento è libera se non contiene fatti."""

import pytest

from searchjob.cv import fidelity
from searchjob.cv.fidelity import AdWords, Cited
from searchjob.profiles import Sheet

MASTER = Sheet.model_validate({
    "basics": {"name": "Mario Bianchi", "location": {"city": "Lecco"}},
    "work": [{"name": "Ditta Finta Srl", "position": "Magazziniere", "startDate": "01/2018", "endDate": "01/2024",
              "highlights": ["Carico e scarico merci", "Coordinati 4 colleghi"]},
             {"name": "Bar Inventato", "position": "Cameriere", "startDate": "01/2016", "endDate": "01/2017"}],
    "education": [{"institution": "Istituto Immaginario", "studyType": "Diploma", "area": "elettrotecnica"}],
    "skills": [{"name": "Carrello elevatore"}],
    "languages": [{"language": "Inglese", "fluency": "B1"}],
    "patenti": [{"categorie": ["B"]}],
})
AD = AdWords(names=("Logistica Esempio Srl", "Indeed"), title="Magazziniere",
             asks="Cercasi magazziniere con esperienza nell'uso del carrello elevatore, patente B, saldatura a filo e "
                  "disponibilità su turni. Gradita conoscenza del gestionale SAP.")

# Lettera tipica e vera per MASTER, con i riferimenti come li dà il Copywriter: passa intera (falso positivo).
LETTER = [
    Cited("Egregio Dott. Rossi,"),
    Cited("con la presente desidero propormi per la posizione di magazziniere pubblicata da Logistica Esempio Srl."),
    Cited("Ho letto con interesse il vostro annuncio su Indeed."),
    Cited("Dal 2018 al 2024 ho lavorato come magazziniere presso Ditta Finta Srl, dove mi occupavo di carico e scarico "
          "merci e ho coordinato una squadra di 4 colleghi.", "work[0]"),
    Cited("In sei anni presso Ditta Finta ho imparato a lavorare con precisione anche sotto pressione.", "work[0]"),
    Cited("So usare il carrello elevatore e ho la patente B.", "skills[0]+patenti[0]"),
    Cited("Ho un diploma in elettrotecnica all'Istituto Immaginario e parlo inglese.", "education[0]+languages[0]"),
    Cited("Prima ho fatto il cameriere al Bar Inventato.", "work[1]"),
    Cited("Sono una persona precisa, affidabile e abituata a lavorare in squadra."),
    Cited("Abito a Lecco.", "basics.location"),
    Cited("Sono disponibile da subito, anche su turni."),
    Cited("Resto a disposizione per un colloquio e Le allego il mio CV."),
    Cited("Ringraziando per l'attenzione, porgo cordiali saluti."),
]


def test_a_true_letter_with_its_references_passes_whole() -> None:
    found = fidelity.provenance(MASTER, LETTER, AD)
    assert fidelity.unsupported(found) == [], [p.sentence for p in fidelity.unsupported(found)]
    assert [p.kind for p in found].count("fatto") == 6
    assert found[3].ref == "work[0]" and found[0].kind == "libera"


@pytest.mark.parametrize(("text", "ref"), [
    ("Ho lavorato dieci anni come magazziniere presso Ditta Finta Srl.", "work[0]"),  # numero (in lettere) assente
    ("Dal 2015 ho lavorato presso Ditta Finta Srl.", "work[0]"),  # data assente
    ("Ho lavorato come magazziniere presso Fincantieri.", "work[0]"),  # datore inventato
    ("Ho lavorato come cameriere presso Ditta Finta Srl.", "work[0]"),  # ruolo di un'altra voce
    ("Presso Ditta Finta Srl mi occupavo di saldatura a filo.", "work[0]"),  # competenza copiata dall'annuncio
    ("Presso Ditta Finta Srl usavo il gestionale SAP.", "work[0]"),  # strumento inventato
    ("So usare il carrello elevatore e ho la patente C.", "skills[0]+patenti[0]"),  # categoria che manca
    ("Ho coordinato 4 colleghi.", "work[1]"),  # numero di un'altra voce
    ("Ho lavorato come magazziniere presso Ditta Finta Srl.", "work[5]"),  # voce che non esiste
    ("Ho lavorato come magazziniere presso Ditta Finta Srl.", "work[0]+work[1]"),  # due voci di lavoro insieme
    ("Ho lavorato come magazziniere presso Ditta Finta Srl.", "qualcosa"),  # riferimento non valido
])
def test_a_fact_missing_from_the_cited_entry_blocks(text: str, ref: str) -> None:
    [p] = fidelity.provenance(MASTER, [Cited(text, ref)], AD)
    assert (p.kind, p.ref) == ("fatto", None) and p.missing


@pytest.mark.parametrize("text", [
    "Ho dieci anni di esperienza nel settore.",  # numero
    "Ho lavorato presso Fincantieri.",  # nome
    "Ho lavorato come cameriere.",  # ruolo del profilo
    "So usare il carrello elevatore.",  # competenza del profilo
    "Ho la patente B.",  # categoria
    "Uso SAP ogni giorno.",  # sigla
    "Mi occupavo di saldatura a filo.",  # requisito dell'annuncio (revisione #241)
    "Conosco bene il gestionale.",
])
def test_a_fact_without_reference_is_a_fact_without_origin(text: str) -> None:
    [p] = fidelity.provenance(MASTER, [Cited(text)], AD)
    assert (p.kind, p.ref) == ("fatto", None)


REAL_AD = AdWords(names=("Officine Esempio Spa", "InfoJobs"), title="Saldatore Lecco",  # titolo e città (`ad_words`)
                  asks="Officine Esempio Spa, azienda leader nella carpenteria metallica, ricerca per ampliamento del "
                       "proprio organico un saldatore a filo e TIG. Il candidato si occuperà di saldatura di strutture "
                       "in acciaio inox e lettura del disegno tecnico. Si richiede: esperienza pregressa nella "
                       "mansione, conoscenza della saldatura a filo, patente B, attenzione al dettaglio, "
                       "disponibilità immediata e a lavorare su turni. Si offre contratto a tempo determinato con "
                       "possibilità di trasformazione. Sede di lavoro: Lecco. Gli interessati possono inviare la "
                       "propria candidatura: i profili selezionati saranno contattati per un colloquio conoscitivo. "
                       "Ringraziamo per l'attenzione.")


def test_a_true_letter_passes_against_a_realistic_ad() -> None:
    """Revisione #241: senza riferimento contano solo i termini tecnici dell'annuncio, mai cortesie e chiusure."""
    letter = [
        Cited("Gentile Responsabile delle Risorse Umane,"),
        Cited("mi candido con interesse per la posizione di saldatore pubblicata su InfoJobs."),
        Cited("Ho letto con attenzione il vostro annuncio e vorrei proporre la mia candidatura."),
        Cited("Dal 2018 al 2024 ho lavorato come magazziniere presso Ditta Finta Srl.", "work[0]"),
        Cited("Ho la patente B.", "patenti[0]"),
        Cited("Sono una persona affidabile, puntuale e abituata a lavorare in gruppo."),
        Cited("Sarei felice di contribuire alla crescita della vostra azienda."),
        Cited("Sono disponibile da subito, anche su turni, e a trasferirmi a Lecco."),
        Cited("Resto a disposizione per un colloquio conoscitivo e vi ringrazio per l'attenzione."),
        Cited("Cordiali saluti."),
    ]
    found = fidelity.provenance(MASTER, letter, REAL_AD)
    assert fidelity.unsupported(found) == [], [(p.sentence, p.missing) for p in fidelity.unsupported(found)]
    for text in ("Mi occupavo di saldatura a filo.", "Conosco l'acciaio inox.", "So leggere il disegno tecnico."):
        [p] = fidelity.provenance(MASTER, [Cited(text)], REAL_AD)
        assert p.kind == "fatto", text


def test_the_ad_title_stays_free_even_if_the_ad_names_its_root() -> None:
    """Falso positivo: «magazzino» nell'annuncio non fa di «mi candido come magazziniere» un fatto."""
    ad = AdWords(title="Magazziniere", asks="Gestione del magazzino e saldatura")
    [p] = fidelity.provenance(MASTER, [Cited("Mi candido come magazziniere.")], ad)
    assert p.kind == "libera", p.missing


def test_answers_born_from_the_sheet_are_checked_on_the_whole_sheet() -> None:
    """Le risposte della banca nate dalla scheda (`seed_from_sheet`) uniscono più voci: si verificano su tutta la
    scheda (`WHOLE_SHEET`), un fatto che la scheda non ha blocca lo stesso."""
    ok = fidelity.provenance(MASTER, [Cited("Inglese (B1)", fidelity.WHOLE_SHEET), Cited("B", fidelity.WHOLE_SHEET),
                                      Cited("Diploma", fidelity.WHOLE_SHEET)], AD)
    assert fidelity.unsupported(ok) == []
    [p] = fidelity.provenance(MASTER, [Cited("Patente B, C e CQC", fidelity.WHOLE_SHEET)], AD)
    assert p.ref is None and "C" in p.missing
    assert fidelity.unsupported(fidelity.provenance(Sheet(), [Cited("Inglese, Francese", fidelity.WHOLE_SHEET)]))


@pytest.mark.parametrize("text", [
    "Gentile Dott.ssa Laura Verdini,", "Spett.le Logistica Esempio Srl,",
    "Mi candido per la posizione di magazziniere.",  # il titolo dell'annuncio non è un fatto sul capo
    "La ringrazio per l'attenzione e resto a disposizione per un colloquio.",
    "Allego il mio CV.", "Cordiali saluti.",
])
def test_courtesy_and_the_ad_are_free(text: str) -> None:
    [p] = fidelity.provenance(MASTER, [Cited(text)], AD)
    assert p.kind == "libera", p.missing


def test_the_ad_title_is_not_free_inside_a_cited_fact() -> None:
    """«Mi candido come magazziniere» è libera; in una frase che cita una voce il ruolo deve stare in quella voce."""
    [p] = fidelity.provenance(MASTER, [Cited("Al Bar Inventato ho lavorato come magazziniere.", "work[1]")], AD)
    assert p.ref is None and "magazziniere" in p.missing


def test_empty_profile_lets_a_generic_letter_pass_and_blocks_facts() -> None:
    generic = [Cited("Gentili responsabili,"), Cited("mi candido per la posizione di magazziniere."),
               Cited("Resto a disposizione per un colloquio.")]
    assert fidelity.unsupported(fidelity.provenance(Sheet(), generic, AD)) == []
    found = fidelity.provenance(Sheet(), [Cited("Ho lavorato presso Ditta Finta Srl.", "work[0]")])
    assert fidelity.unsupported(found) == found


def test_empty_input_has_nothing_to_check() -> None:
    assert fidelity.provenance(Sheet(), []) == []
    assert fidelity.provenance(Sheet(), [Cited("   ")]) == []


def test_only_facts_without_ref_block() -> None:
    items = [fidelity.Provenance(sentence="Grazie per l'attenzione.", ref=None, kind="libera"),
             fidelity.Provenance(sentence="Magazziniere alla Ditta Finta.", ref="work[0]", kind="fatto"),
             fidelity.Provenance(sentence="Patente C.", ref=None, kind="fatto")]
    assert fidelity.unsupported(items) == [items[2]]


def test_align_keeps_the_references_of_unchanged_sentences() -> None:
    cited = [Cited("Gentili responsabili,"), Cited("Ho lavorato presso Ditta Finta Srl.", "work[0]"),
             Cited("Grazie.")]
    text = "Ho lavorato presso   Ditta Finta Srl. Ho anche lavorato in Fincantieri.\n\nGrazie."
    assert fidelity.align(text, cited) == [Cited("Ho lavorato presso Ditta Finta Srl.", "work[0]"),
                                           Cited("Ho anche lavorato in Fincantieri."), Cited("Grazie.")]
    assert fidelity.align("Uno. Due.", []) == [Cited("Uno."), Cited("Due.")]


def test_entries_carry_their_ids_for_the_ai() -> None:
    data = fidelity.with_ids(MASTER)
    assert data["work"][1]["id"] == "work[1]" and data["patenti"][0]["id"] == "patenti[0]"
    assert fidelity.with_ids(Sheet())["work"] == []
