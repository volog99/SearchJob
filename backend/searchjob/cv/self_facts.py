"""Parole che dicono un fatto sul capo anche senza maiuscola e senza il profilo: ruoli, lingue, titoli di studio
(revisione del gruppo dell'invio). Servono a `facts_beyond`: una risposta tratta dalla lettera non può aggiungere
«Sono stato elettricista» o «Parlo tedesco». Nel dubbio una parola conta come fatto: la risposta passa al capo.
Riceve parole già in minuscolo e senza accenti."""

_LANGUAGES = frozenset("""italiano italiana inglese tedesco tedesca francese spagnolo spagnola portoghese russo russa
    cinese arabo araba giapponese rumeno rumena romeno romena albanese polacco polacca ucraino ucraina olandese greco
    greca turco turca hindi coreano coreana svedese norvegese danese finlandese ungherese ceco ceca slovacco croato serbo
    bulgaro sloveno latino filippino tagalog urdu bengalese punjabi madrelingua bilingue lingue""".split())
_DEGREES = frozenset("""laurea lauree laureato laureata diploma diplomi diplomato diplomata master dottorato maturita
    qualifica qualificato qualificata attestato attestati certificato certificata certificazione certificazioni
    abilitazione abilitato abilitata patentino perito ragioniere ragioniera geometra ingegnere ingegneria
    specializzazione specializzato specializzata triennale magistrale alberghiero alberghiera""".split())
_ROLES = frozenset("""operaio operaia addetto addetta tecnico tecnica impiegato impiegata commesso commessa cuoco cuoca
    idraulico meccanico insegnante assistente dirigente consulente manager badante segretario segretaria medico
    architetto avvocato pizzaiolo falegname bracciante custode receptionist chef sommelier steward hostess pilota
    fattorino contabile educatrice infermiera""".split())
_ROLE_ENDINGS = ("ista", "isti", "iere", "ieri", "iera", "tore", "tori", "trice", "trici", "ologo", "ologa", "aio", "aia")
# parole comuni che finiscono come un ruolo
_NOT_ROLES = frozenset("""mestiere mestieri quartiere carriera carriere maniera barriera frontiera bandiera filiera
    preghiera giornaliera giornalieri pensieri volentieri settore settori fattore fattori motore motori lista vista
    rivista intervista conquista gennaio febbraio migliaia centinaia""".split())
# dopo queste parole viene di solito un ruolo: «sono stato cuoco», «lavoro come operaio», «ho fatto il barista»
_ROLE_BEFORE = frozenset({"come", "stato", "stata", "stati", "state", "ero", "eravamo"})
_DOING = frozenset({"fatto", "faccio", "facevo", "fa", "fare"})
_FILLERS = frozenset("""il lo la l i gli le un uno una molto anche sempre gia piu poi bene questo questa quello quella
    nel nella nei nelle del della dei delle al alla ai alle con per tra fra in a di da e ed o che non mai ancora
    sicuro sicura certo certa felice lieto lieta contento contenta""".split())


def _role(word: str) -> bool:
    return word not in _NOT_ROLES and (word in _ROLES or (len(word) >= 6 and word.endswith(_ROLE_ENDINGS)))


def claimed(words: list[str]) -> list[str]:
    """Le parole di una frase che dicono un ruolo, una lingua o un titolo di studio; dopo «sono stato», «come»,
    «ho fatto il» ogni parola piena conta come ruolo."""
    out: list[str] = []
    for i, word in enumerate(words):
        before = words[i - 1] if i else ""
        after_doing = i > 1 and words[i - 2] in _DOING and before in ("il", "la", "lo", "l")
        if (word in _LANGUAGES or word in _DEGREES or _role(word)
                or ((before in _ROLE_BEFORE or after_doing) and len(word) >= 4 and word not in _FILLERS)):
            out.append(word)
    return out
