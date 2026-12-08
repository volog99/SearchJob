"""Contratti dell'indagine online (spec `2026-12-07-indagine-online.md` §4.1, §4.5, §6.2).

I raccoglitori (`collectors/`), la sintesi, il servizio e le route si parlano solo con questi tipi."""

import hashlib
import re
import time
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, Literal, Protocol

import httpx
from pydantic import BaseModel, Field

from searchjob.inquiry.policy import EXCERPT_MAX, BlockedSites, InquiryLimiter
from searchjob.inquiry.policy import (
    MAX_EVIDENCE as MAX_EVIDENCE,  # tetti in policy.py, riesportati qui
)
from searchjob.jobs import DdgsBackend, SearchBackend

SubjectKind = Literal["azienda", "agenzia", "persona"]
Category = Literal["dipendenti", "clienti", "notizie", "community", "ufficiali", "annuncio"]  # annuncio = segnali locali
Match = Literal["certa", "probabile", "incerta"]  # quanto la prova riguarda davvero il soggetto
SourceState = Literal["letta", "vuota", "attesa_capo", "bloccata", "errore", "saltata"]
InquiryStatus = Literal["in_attesa_conferma", "in_corso", "pronta", "errore"]
AlarmKind = Literal["truffa", "cause", "stipendi_in_ritardo", "licenziamenti", "annuncio_fantasma", "crisi", "altro"]

GIUDIZIO_MAX, FRASE_MAX, SEZIONE_FRASE_MAX = 5, 220, 300

_WORDS = re.compile(r"[a-z0-9]+")


def _norm(text: str | None) -> str:
    """Minuscole, senza accenti né punteggiatura: «Rossi S.p.A.» e «rossi spa» hanno la stessa chiave."""
    plain = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode().lower()
    return "".join(_WORDS.findall(plain))


class Subject(BaseModel):
    kind: SubjectKind
    name: str  # come nell'annuncio; senza nome il Subject non si crea (§4.2)
    domain: str | None = None  # sito dell'azienda, se noto
    vat: str | None = None  # partita IVA trovata nel testo (T7)
    city: str | None = None
    employer: str | None = None  # per la persona: azienda o agenzia per cui recluta

    def key(self) -> str:
        """Chiave della cache per soggetto (§4.5): tipo + nome normalizzato + dominio (per la persona anche
        `employer`, così due omonimi che reclutano per aziende diverse non si confondono)."""
        domain = (self.domain or "").lower().removeprefix("www.")
        extra = _norm(self.employer) if self.kind == "persona" else ""
        raw = "|".join((self.kind, _norm(self.name), domain, extra))
        return hashlib.sha256(raw.encode()).hexdigest()


class Evidence(BaseModel):  # una prova: mai pagine intere
    n: int = 0  # numero citato dalla sintesi (lo assegna il servizio)
    category: Category
    site: str  # host; «annuncio» per i segnali locali
    url: str | None = None  # per i segnali locali l'URL dell'annuncio, se c'è
    title: str = ""
    excerpt: str = Field(max_length=EXCERPT_MAX)  # ripulito da sanitize_external
    published_at: date | None = None  # dalla pagina o dal motore; None = «data non indicata»
    match: Match = "incerta"  # i raccoglitori lasciano «incerta»: la decide `relevance.apply`
    rating: float | None = None  # voto del sito, se c'è (es. 3,4/5)


class SourceStatus(BaseModel):
    site: str  # «motore» per il backend di ricerca
    status: SourceState
    url: str | None = None  # link da aprire a mano se bloccata
    detail: str = ""  # «CAPTCHA», «accesso richiesto», «429», … (in italiano, mai nomi di eccezioni)


@dataclass
class PendingHandoff:
    """Un sito bloccato da passare al capo **dopo** la raccolta automatica (§4.3, scelta 3B): così l'attesa del capo
    non ferma un raccoglitore né consuma la scadenza delle altre fonti. `resume` apre la finestra visibile e
    continua la lettura; ritorna le prove nuove e lo stato finale, che sostituisce il `bloccata` di prima."""

    subject_key: str
    site: str
    resume: Callable[[], tuple[list[Evidence], SourceStatus]]


@dataclass
class CollectContext:
    """Ciò che un raccoglitore riceve (§4.5). `search` = `websearch.get_backend()` per azienda e agenzia;
    `search_person` è **sempre** `DdgsBackend()`: i raccoglitori della persona usano solo lui (mai Tavily o Brave).
    `on_status` dice al servizio lo stato di una fonte mentre il lavoro gira: il passaggio al capo (§4.3) lo chiama
    con `attesa_capo` quando apre il browser visibile e con lo stato finale quando ha finito.
    `handoffs`: i passaggi al capo rinviati, che il servizio esegue dopo la raccolta (`handoff.run_pending`);
    `robots`: robots.txt letti in questa indagine, uno per sito (solo con l'interruttore acceso)."""

    search: SearchBackend
    search_person: DdgsBackend
    client: httpx.Client
    browser: Callable[[], Any]
    limiter: InquiryLimiter
    blocked: BlockedSites
    deadline: float  # sullo stesso orologio di `clock` (di serie `time.monotonic`)
    report: Callable[[str], None]
    on_status: Callable[[SourceStatus], None] = lambda _status: None
    clock: Callable[[], float] = time.monotonic
    handoffs: list[PendingHandoff] = field(default_factory=list)
    robots: dict[str, Any] = field(default_factory=dict)

    def expired(self) -> bool:
        return self.clock() >= self.deadline


class Collector(Protocol):
    name: str

    def collect(self, subject: Subject, ctx: CollectContext) -> tuple[list[Evidence], list[SourceStatus]]: ...


class Sentence(BaseModel):
    frase: str = Field(max_length=FRASE_MAX)
    fonti: list[int] = Field(min_length=1)


class Alarm(Sentence):
    tipo: AlarmKind
    isolata: bool = False  # una sola fonte: «segnalazione isolata» (la decide la verifica locale, §6.3)


class SectionSentence(BaseModel):
    frase: str = Field(max_length=SEZIONE_FRASE_MAX)
    fonti: list[int] = Field(min_length=1)


class Sections(BaseModel):
    dipendenti: list[SectionSentence] = Field(default_factory=list)
    clienti: list[SectionSentence] = Field(default_factory=list)
    notizie: list[SectionSentence] = Field(default_factory=list)
    community: list[SectionSentence] = Field(default_factory=list)
    ufficiali: list[SectionSentence] = Field(default_factory=list)


class Report(BaseModel):
    """Uscita del ruolo `reputazione_soggetto` (§6.2) dopo la verifica locale; `tolte` = frasi tolte (§6.3)."""

    giudizio: list[Sentence] = Field(default_factory=list, max_length=GIUDIZIO_MAX)
    allarmi: list[Alarm] = Field(default_factory=list)
    sezioni: Sections = Field(default_factory=Sections)
    tolte: int = 0


class InquiryEstimate(BaseModel):
    """Nome unico nello schema dell'API: `Estimate` c'è già (`ai/estimate.py`) e il client generato li confonderebbe
    (regola 53)."""

    searches: int
    pages: int
    tokens: int


Estimate = InquiryEstimate


class SubjectOut(Subject):
    included: bool = True  # la persona è spenta di serie: la finestra la mostra con la casella vuota
    updated_at: datetime | None = None  # data delle prove riusate dalla cache (None = ancora da raccogliere)


class InquiryOut(BaseModel):
    status: InquiryStatus
    created_at: datetime
    updated_at: datetime | None = None
    subjects: list[SubjectOut] = Field(default_factory=list)
    report: Report | None = None
    sources: list[SourceStatus] = Field(default_factory=list)
    evidence: list[Evidence] = Field(default_factory=list)
    progress: int = 0
    detail: str = ""  # riga del passo: «Cerco nei motori (3/14)»
    estimate: Estimate | None = None
    error: str | None = None  # in italiano, per lo stato `errore`
    stale: bool = False  # testo incollato che il giudizio non ha ancora letto
    saved: bool = True  # falso: risposta non salvata (annuncio senza chi assume), nulla da eliminare
