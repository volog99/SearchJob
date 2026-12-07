import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, Column
from sqlmodel import Field, SQLModel

from searchjob.jobs import default_criteria_levels, default_reliability_levels


class AppSettings(SQLModel, table=True):
    __tablename__ = "app_settings"
    id: int = Field(default=1, primary_key=True)
    score_threshold: int = 7  # VOTO da 1 a 10 (era il punteggio 0-100): «sopra la soglia» = voto >= soglia
    search_every_hours: int = 24
    discovery_every_days: int = 30
    followup_days: int = 10
    deadline_days: int | None = 3  # annunci salvati che scadono entro N giorni in «Da fare oggi» (0/vuoto = spento)
    source_notify_after: int | None = 3  # errori di fila di una fonte prima dell'avviso (0/vuoto = nessun avviso)
    source_off_after: int | None = None  # errori di fila dopo cui la fonte si spegne (0/vuoto = mai)
    # manutenzione (otto funzioni §2.6): annunci scartati o scaduti da più di N mesi proposti per la pulizia
    cleanup_months: int | None = 6  # 0/vuoto = nessuna proposta automatica (il pulsante usa 6)
    # limiti del clic manuale, di serie (spec dell'invio §6.3, scelta 2A, F21); vuoto = nessun limite
    daily_apply_cap: int | None = 3
    min_apply_score: int | None = 75  # = jobs.min_score_for_vote(8), sulla scala 0–100
    # «Da solo» (spec ridisegno §5.0 A): spento di serie; acceso, l'agente invia al massimo N al giorno, sopra il voto minimo
    auto_apply: bool = False
    auto_apply_daily_cap: int = 3  # = applications.gate.DEFAULT_LIMITS.daily_cap
    auto_apply_min_vote: int = 8
    privacy_note: str | None = Field(default=None, max_length=600)  # informativa; vuota = testo di serie
    auto_apply_site_gap_min: int = 20  # minuti tra due invii allo stesso sito (mai meno di 20, §6.3)
    auto_apply_company_wait_days: int = 30  # giorni tra due candidature alla stessa azienda
    auto_learn_min_vote: int = 7  # tra quali voti l'apprendimento può spostare la soglia (7–9, scelta 2A)
    auto_learn_max_vote: int = 9
    export_after_run: bool = False  # il file delle candidature riscritto dopo ogni giro
    # criteri e affidabilità a 4 livelli (0 Non conta, 1 Poco, 2 Conta, 3 Molto), spec ridisegno §3.3
    criteria_levels: dict[str, Any] = Field(default_factory=default_criteria_levels, sa_column=Column(JSON))
    reliability_levels: dict[str, Any] = Field(default_factory=default_reliability_levels, sa_column=Column(JSON))
    portals: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))  # tutti disattivati
    notify_above_threshold: bool = True
    # affinità in locale (spec 2026-11-11 §5.2): prefiltro spento finché non si misura sui dati veri
    affinity_prefilter: bool = False
    affinity_threshold: int = 15  # tarata su ~400 annunci veri: a 15 % resta il 98–100 % dei pertinenti
    show_technical: bool = False  # «Mostra dettagli tecnici»: token, scheda Sviluppo, stato del sistema (spec Fase 10 §10.5)
    auto_accept_proposals: bool = True  # i dati senza conflitto dei documenti entrano da soli (spec Fase 9 §2)
    weekly_summary_email: bool = False
    # spento = utente unico senza password (spec 2026-11-12): token automatico, pagine degli account nascoste
    multi_user: bool = False
    onboarding_done: bool = False  # giro iniziale finito (prima lo segnava la cassaforte creata con la password)
    allow_signup: bool = False  # registrazione di nuovi utenti: chiusa di default, la apre solo l'amministratore
    dev_mode: bool = False  # modalità sviluppatore (spec §9): solo amministratore, spenta di default
    stale_days: int = 45  # annunci fantasma (spec Annunci affidabili §3)
    stale_malus: int = 10
    repost_count: int = 3
    repost_malus: int = 5
    # segnali di annuncio fantasma (spec 2026-11-11 §5.3): 0 = spento
    ghost_no_deadline_malus: int = 2
    ghost_unstructured_malus: int = 3
    ghost_gone_malus: int = 15
    ghost_multicity_malus: int = 5
    requirement_cap: int = 50  # punteggio massimo con un requisito obbligatorio mancante
    minimi_malus: int = 15  # RAL sotto i minimi del CCNL
    routing_url: str | None = Field(default=None, max_length=300)  # server OSRM proprio (vuoto = FOSSGIS)
    protected_bonus: int = 10  # annunci L. 68/99 compatibili con l'iscrizione dell'utente
    keyword_cap: int = 5  # parole chiave dell'annuncio che il Redattore può aggiungere (spec CV e colloqui §2)
    style_max_rewritten: int = 70  # % di frasi riscritte oltre cui si avvisa
    style_max_length_delta: int = 50  # % di differenza nella lunghezza media delle frasi
    privacy_clause: str = Field(default="automatica", max_length=12)  # automatica | sempre | mai
    spont_mode: str = Field(default="B", max_length=1)  # B: approvazione a gruppi | C: automatica
    spont_daily_cap: int = 5  # candidature spontanee al giorno: tetto sempre attivo
    spont_followup_days: int = 14  # un solo sollecito per le spontanee
    spont_radius_km: int | None = None  # vuoto = raggio delle preferenze
    spont_auto_find: bool = False  # «Trova aziende» automatico ogni 30 giorni
    spont_last_auto_find: datetime | None = None
    spont_paused_until: datetime | None = None  # coda in pausa dopo un errore SMTP
    spont_recontact_months: int = 6  # candidature spontanee: mesi prima di ricontattare un'azienda
    experiments_enabled: bool = False  # esperimenti A/B (spec Analisi dei risultati §3)
    exp_min_n: int = 30  # candidature minime per variante
    exp_threshold: int = 90  # % di probabilità per dichiarare un vincitore
    exp_cap: int = 60  # tetto per variante: oltre, «nessuna differenza»
    ai_weekly_comment: bool = True  # osservazioni dell'Assistente nel riepilogo settimanale
    default_variants: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))  # vincitrici applicate
    default_send_window: str | None = Field(default=None, max_length=12)  # mattina | pomeriggio
    places_monthly_cap: int = 4500  # richieste Google Places al mese, sotto la soglia gratuita (5.000)
    auto_ai_monthly_cap_eur: float = 2.0  # tetto al mese delle chiamate AI automatiche (lettera aggiornata da sola)
    system_search_monthly_cap_eur: float = 1.0  # «Cerca con il sistema»: tetto AI al mese (spec SR §4)
    places_usage: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))  # {mese, richieste}
    moderate_rate: bool = True  # limiti delle fonti (spec Fonti intelligenti §8): tutto acceso di default
    confirm_ai_cost: bool = True
    respect_robots: bool = False  # robots.txt è informazione (decisione del capo, 06/12/2026): lo accende l'utente
    blocked_list: bool = False  # parte spenta (decisione del 06/12/2026): chi la accende sceglie di evitare quei portali
    open_portals: list[str] = Field(default_factory=list, sa_column=Column(JSON))  # portali delicati accesi dall'utente
    request_pace_seconds: float = 2.0  # pausa tra due richieste allo stesso sito
    site_pace: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))  # {sito: secondi}, vale sul default
    # pagine lette con il modello locale (NuExtract) in un giro di ricerca: ~1 min di GPU a pagina (spec estrazione
    # locale §4b); le altre aspettano il giro dopo
    local_pages_per_run: int = 10
    # pagine lette con il browser (Chromium, ~200-400 MB e qualche secondo l'una, spec js-formati §4) in un giro di
    # ricerca; le altre aspettano il giro dopo
    rendered_pages_per_run: int = 10
    reviews_reddit: bool = False  # recensioni da Reddit (API ufficiale): facoltativo, spento di default
    # notifiche per evento (§8.3): {evento: {"app": bool}}; evento assente = acceso
    notify_events: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON, nullable=False,
                                                                                    server_default="{}"))


class SettingChange(SQLModel, table=True):
    """Registro delle modifiche (F51): una riga per voce cambiata, con il valore prima e dopo."""

    __tablename__ = "setting_change"
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    at: datetime = Field(default_factory=lambda: datetime.now(UTC), index=True)
    section: str = Field(max_length=20, index=True)
    key: str = Field(max_length=60)
    sub: str | None = Field(default=None, max_length=40)
    before: Any = Field(default=None, sa_column=Column(JSON))
    after: Any = Field(default=None, sa_column=Column(JSON))
    who: str = Field(default="", max_length=120)
    reason: str | None = Field(default=None, max_length=300)  # perché, per i cambi fatti da SearchJob
    undone: bool = False
