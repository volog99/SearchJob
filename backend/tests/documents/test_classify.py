from datetime import date

import pytest

from searchjob.documents.classify import classify, find_expiry

CASES = [
    ("CEDOLINO PAGA Novembre 2025\nMatricola 0042 Qualifica Operaio Livello 4\nRetribuzione 1.850,00\n"
     "Trattenute 412,00\nNetto in busta 1.438,00", "Cedolino paga", "previdenza"),
    ("CERTIFICAZIONE UNICA 2025\nDati relativi al sostituto d'imposta\nRedditi di lavoro dipendente",
     "Certificazione Unica", "previdenza"),
    ("INPS\nESTRATTO CONTO CONTRIBUTIVO\nPeriodo dal 01/03/2019 al 31/08/2021 settimane 130 contributi",
     "Estratto conto contributivo INPS", "previdenza"),
    ("Regione Lombardia\nSCHEDA ANAGRAFICA PROFESSIONALE\nCentro per l'impiego di Bergamo\nEsperienze lavorative",
     "Scheda anagrafica professionale (SAP)", "impiego"),
    ("ANPAL - Dichiarazione di immediata disponibilità al lavoro\nStato di disoccupazione dal 01/01/2025",
     "Dichiarazione di immediata disponibilità (DID)", "impiego"),
    ("PATTO DI SERVIZIO PERSONALIZZATO\nCentro per l'impiego di Brescia\nPolitiche attive del lavoro",
     "Patto di servizio", "impiego"),
    ("Modello UNILAV\nDatore di lavoro: Logistica Nord S.r.l.\nData inizio 01/03/2022\nTipologia contrattuale",
     "Contratto di lavoro (UNILAV)", "lavoro"),
    ("Spett.le Giulia Finta\nOGGETTO: PROPOSTA DI ASSUNZIONE\nSiamo lieti di offrirle il ruolo di magazziniera, "
     "CCNL Commercio, livello 4, retribuzione annua lorda 24.000 euro, periodo di prova 60 giorni, sede di lavoro "
     "Bergamo. In attesa della sua accettazione", "Lettera d'offerta / proposta di assunzione", "lavoro"),
    ("LETTERA D'OFFERTA\nRAL 31.000 euro su 14 mensilità\nData di inizio: 01/02/2027",
     "Lettera d'offerta / proposta di assunzione", "lavoro"),
    ("ATTESTATO DI FORMAZIONE\nFormazione generale e specifica dei lavoratori\nart. 37 D.Lgs. 81/08 rischio basso",
     "Attestato sicurezza sul lavoro", "formazione"),
    ("ATTESTATO\nCorso HACCP per alimentaristi\nIgiene degli alimenti", "Attestato HACCP", "formazione"),
    ("ATTESTATO DI ABILITAZIONE\nConduzione di carrelli elevatori semoventi con conducente a bordo\n"
     "Accordo Stato-Regioni 22/02/2012", "Attestato carrelli elevatori", "formazione"),
    ("DIPLOMA DI ISTRUZIONE SECONDARIA SUPERIORE\nIstituto tecnico\nEsame di Stato conseguito con votazione 80/100",
     "Diploma o titolo di studio", "formazione"),
    ("CURRICULUM VITAE\nMarco Bianchi\nEsperienza professionale\nIstruzione e formazione\nCompetenze\nLingue",
     "Curriculum vitae", "lavoro"),
    ("VERBALE DI ACCERTAMENTO\nCommissione medica per l'invalidità civile\nPercentuale 67%\nL. 68/99",
     "Verbale di invalidità / L. 68/99", "salute"),
]


@pytest.mark.parametrize(("text", "doc_type", "category"), CASES)
def test_classify_recognizes_italian_documents(text: str, doc_type: str, category: str) -> None:
    found = classify(text)
    assert found is not None and (found.doc_type, found.category) == (doc_type, category)
    assert found.sensitive is (category == "salute")


def test_classify_tolerates_ocr_errors() -> None:
    found = classify("CEDOLIN0 PAGA Marzo\nRetribuzlone lorda\nTrattenute\nNetto in busta 1.200,00")
    assert found is not None and found.doc_type == "Cedolino paga"


def test_classify_cv_mentioning_payslips_stays_a_cv() -> None:
    cv = ("CURRICULUM VITAE\nAddetta paghe\nElaborazione di cedolini e buste paga, trattenute e retribuzioni\n"
          "Esperienza professionale\nIstruzione\nCompetenze\nLingue")
    found = classify(cv)
    assert found is not None and found.doc_type == "Curriculum vitae"


def test_classify_cv_of_a_recruiter_is_not_an_offer_letter() -> None:
    """Falso positivo: chi seleziona personale scrive «proposte di assunzione» nel CV, che resta un CV."""
    cv = ("CURRICULUM VITAE\nSelezionatrice\nPreparazione delle proposte di assunzione e delle lettere d'offerta, "
          "periodo di prova e retribuzione annua lorda\nEsperienza professionale\nIstruzione\nCompetenze\nLingue")
    found = classify(cv)
    assert found is not None and found.doc_type == "Curriculum vitae"


def test_classify_job_ad_is_not_an_offer_letter() -> None:
    """Falso positivo: un annuncio salvato come file ha titolo «Offerta di lavoro», RAL, CCNL e livello."""
    ad = "OFFERTA DI LAVORO\nCercasi magazziniere, CCNL Commercio livello 4, RAL 24.000 euro. Inviare il CV"
    found = classify(ad)
    assert found is None or found.doc_type != "Lettera d'offerta / proposta di assunzione"


@pytest.mark.parametrize("text", [None, "", "Lista della spesa: pane, latte, uova", "SAPONE e detersivi"])
def test_classify_unknown_returns_none(text: str | None) -> None:
    assert classify(text) is None


@pytest.mark.parametrize(("text", "expected"), [
    ("ATTESTATO carrelli\nData di scadenza: 15/05/2026", date(2026, 5, 15)),
    ("Valido fino al 31.12.2027", date(2027, 12, 31)),
    ("SCADENZA 03/2031", date(2031, 3, 31)),
    ("Corso del 12/01/2020, nessun termine", None),
    (None, None),
])
def test_find_expiry_reads_date_near_keyword(text: str | None, expected: date | None) -> None:
    assert find_expiry(text) == expected


# Documenti sanitari riconosciuti sul PC (analisi S1): (nome del tipo, righe del documento finto)
HEALTH_CASES = [
    ("Certificato medico o di malattia", ["CERTIFICATO DI MALATTIA", "Il medico curante dott. Finti attesta",
                                          "Prognosi di giorni 5", "Inizio malattia 03/11/2026"]),
    ("Idoneità alla mansione", ["GIUDIZIO DI IDONEITA ALLA MANSIONE", "Il medico competente, sorveglianza sanitaria",
                                "D.Lgs. 81/2008: idoneo con limitazioni"]),
    ("Referto o cartella clinica", ["REFERTO", "Paziente: Mario Finti", "Anamnesi e diagnosi", "Terapia consigliata"]),
    ("Prescrizione medica", ["RICETTA ELETTRONICA", "Servizio Sanitario Nazionale", "Assistito: Mario Finti",
                             "Posologia: una compressa al giorno"]),
    ("Esenzione ticket", ["ATTESTATO DI ESENZIONE", "Azienda sanitaria locale", "Codice esenzione 048",
                          "Esenzione per patologia"]),
    ("Certificato di gravidanza", ["CERTIFICATO DI GRAVIDANZA", "Data presunta del parto 10/04/2027",
                                   "Settimana di gravidanza 18"]),
    ("Certificato di infortunio INAIL", ["CERTIFICATO DI INFORTUNIO", "INAIL sede di Bergamo",
                                         "Prognosi di giorni 20", "Lesione alla mano destra"]),
    ("Certificato vaccinale", ["CERTIFICATO VACCINALE", "Vaccinazione antitetanica", "Dose di richiamo, lotto AB123",
                               "Somministrazione presso ASL"]),
]


@pytest.mark.parametrize(("doc_type", "lines"), HEALTH_CASES)
def test_classify_health_documents_are_sensitive(doc_type: str, lines: list[str]) -> None:
    found = classify("\n".join(lines))
    assert found is not None and (found.doc_type, found.category, found.sensitive) == (doc_type, "salute", True)


def test_classify_health_words_in_a_cv_stay_a_cv() -> None:
    cv = ("CURRICULUM VITAE\nMarco Bianchi\nEsperienza professionale\nOperatore socio sanitario: assistenza al paziente, "
          "terapia e somministrazione dei farmaci in reparto\nIstruzione\nCompetenze\nLingue")
    found = classify(cv)
    assert found is not None and found.doc_type == "Curriculum vitae" and not found.sensitive
