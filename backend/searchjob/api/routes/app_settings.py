from typing import Annotated, Literal

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from searchjob.api.deps import AdminUser, CurrentUser, SessionDep
from searchjob.applications import export_blocked, gate, remove_exports
from searchjob.catalog.portals import portal_ids
from searchjob.jobs.levels import CRITERIA_KEYS, RELIABILITY_KEYS, check_levels
from searchjob.settings.models import AppSettings
from searchjob.settings.sections import reset_section
from searchjob.settings.service import get_settings, update_settings

router = APIRouter(prefix="/settings/app", tags=["app_settings"])
Positive = Annotated[int, Field(ge=1)]


class AppSettingsIn(BaseModel):
    score_threshold: Annotated[int, Field(ge=1, le=10)] | None = None  # voto da 1 a 10
    search_every_hours: Positive | None = None
    discovery_every_days: Positive | None = None
    followup_days: Positive | None = None
    deadline_days: Annotated[int, Field(ge=0, le=60)] | None = None
    cleanup_months: Annotated[int, Field(ge=0, le=120)] | None = None  # manutenzione: 0 = nessuna proposta
    rendered_pages_per_run: Annotated[int, Field(ge=0, le=200)] | None = None  # pagine col browser: 0 = spento
    source_notify_after: Annotated[int, Field(ge=0, le=50)] | None = None  # errori di fila prima dell'avviso
    source_off_after: Annotated[int, Field(ge=0, le=50)] | None = None  # errori di fila prima dello spegnimento
    daily_apply_cap: Positive | None = None
    min_apply_score: Annotated[int, Field(ge=0, le=100)] | None = None
    auto_apply: bool | None = None  # «Da solo»
    auto_apply_daily_cap: Annotated[int, Field(ge=1, le=5)] | None = None
    auto_apply_min_vote: Annotated[int, Field(ge=1, le=10)] | None = None
    privacy_note: Annotated[str, Field(max_length=600)] | None = None  # informativa nelle email di «Da solo»
    auto_apply_site_gap_min: Annotated[int, Field(ge=20, le=1440)] | None = None
    auto_apply_company_wait_days: Annotated[int, Field(ge=7, le=365)] | None = None
    auto_learn_min_vote: Annotated[int, Field(ge=7, le=9)] | None = None
    auto_learn_max_vote: Annotated[int, Field(ge=7, le=9)] | None = None
    export_after_run: bool | None = None
    criteria_levels: dict[str, int] | None = None  # criterio → livello 0-3 (si unisce la voce inviata)
    reliability_levels: dict[str, int] | None = None
    portals: dict[str, bool] | None = None
    notify_above_threshold: bool | None = None
    multi_user: bool | None = None
    onboarding_done: bool | None = None  # utente unico senza password quando è spento (spec 2026-11-12)
    affinity_prefilter: bool | None = None  # affinità in locale (spec 2026-11-11 §5.2)
    affinity_threshold: Annotated[int, Field(ge=0, le=100)] | None = None
    weekly_summary_email: bool | None = None
    stale_days: Positive | None = None  # annunci affidabili (spec AA §3–6)
    stale_malus: Annotated[int, Field(ge=0, le=50)] | None = None
    repost_count: Annotated[int, Field(ge=2, le=20)] | None = None
    repost_malus: Annotated[int, Field(ge=0, le=50)] | None = None
    ghost_no_deadline_malus: Annotated[int, Field(ge=0, le=50)] | None = None  # annuncio fantasma (T8)
    ghost_unstructured_malus: Annotated[int, Field(ge=0, le=50)] | None = None
    ghost_gone_malus: Annotated[int, Field(ge=0, le=50)] | None = None
    ghost_multicity_malus: Annotated[int, Field(ge=0, le=50)] | None = None
    requirement_cap: Annotated[int, Field(ge=0, le=100)] | None = None
    minimi_malus: Annotated[int, Field(ge=0, le=50)] | None = None
    routing_url: Annotated[str, Field(max_length=300)] | None = None  # server OSRM proprio (vuoto = FOSSGIS)
    protected_bonus: Annotated[int, Field(ge=0, le=30)] | None = None
    keyword_cap: Annotated[int, Field(ge=0, le=15)] | None = None
    style_max_rewritten: Annotated[int, Field(ge=10, le=100)] | None = None
    style_max_length_delta: Annotated[int, Field(ge=10, le=200)] | None = None
    privacy_clause: Literal["automatica", "sempre", "mai"] | None = None
    places_monthly_cap: Annotated[int, Field(ge=0, le=5000)] | None = None
    system_search_monthly_cap_eur: Annotated[float, Field(ge=0, le=100)] | None = None  # vuoto = 1 €
    spont_mode: Literal["B", "C"] | None = None
    spont_daily_cap: Annotated[int, Field(ge=1, le=50)] | None = None
    spont_followup_days: Annotated[int, Field(ge=3, le=60)] | None = None
    spont_recontact_months: Annotated[int, Field(ge=1, le=24)] | None = None
    spont_radius_km: Annotated[int, Field(ge=1, le=200)] | None = None
    spont_auto_find: bool | None = None
    experiments_enabled: bool | None = None
    exp_min_n: Annotated[int, Field(ge=5, le=100)] | None = None
    exp_threshold: Annotated[int, Field(ge=60, le=99)] | None = None
    exp_cap: Annotated[int, Field(ge=10, le=200)] | None = None
    ai_weekly_comment: bool | None = None
    reviews_reddit: bool | None = None
    notify_events: dict[str, dict[str, bool]] | None = None  # {evento: {app, email}}; vuoto = tutto acceso
    show_technical: bool | None = None
    allow_signup: bool | None = None
    auto_accept_proposals: bool | None = None
    auto_ai_monthly_cap_eur: Annotated[float, Field(ge=0, le=100)] | None = None  # vuoto = 2 €
    # un campo sconosciuto è un errore: mai un 200 che non salva nulla (falso «Salvato»)
    model_config = ConfigDict(extra="forbid")

    @field_validator("routing_url")
    @classmethod
    def _http_url(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        value = value.strip().rstrip("/")
        if not value.startswith(("http://", "https://")):
            raise ValueError("Indirizzo del server dei percorsi: deve iniziare con http:// o https://")
        return value

    @model_validator(mode="after")
    def _auto_apply_needs_limits(self) -> AppSettingsIn:
        """«Da solo» invia senza chiedere: voto minimo e tetto al giorno non si lasciano vuoti."""
        sent = self.model_fields_set
        empty = [k for k in ("auto_apply_daily_cap", "auto_apply_min_vote") if k in sent and getattr(self, k) is None]
        if empty and self.auto_apply is not False:
            raise ValueError("Voto minimo e tetto al giorno di «Da solo» sono obbligatori: non si lasciano vuoti")
        return self

    @field_validator("criteria_levels")
    @classmethod
    def _criteria(cls, value: dict[str, int] | None) -> dict[str, int] | None:
        return check_levels(value, CRITERIA_KEYS)

    @field_validator("reliability_levels")
    @classmethod
    def _reliability(cls, value: dict[str, int] | None) -> dict[str, int] | None:
        return check_levels(value, RELIABILITY_KEYS)

    @field_validator("portals")
    @classmethod
    def _known_portals(cls, value: dict[str, bool] | None) -> dict[str, bool] | None:
        if value and set(value) - set(portal_ids()):
            raise ValueError(f"Portali ammessi: {', '.join(portal_ids())}")
        return value


class AppSettingsResetIn(BaseModel):
    section: Literal["generale", "ai", "ricerca", "valutazione", "candidature", "notifiche", "avanzate"]


@router.get("", response_model=AppSettings)
def read_app_settings(session: SessionDep, _: CurrentUser) -> AppSettings:
    return get_settings(session)


class AutoSendOut(BaseModel):
    available: bool  # tutti i pezzi dell'invio automatico ci sono (spec dell'invio §6.3)
    enabled: bool  # disponibile e acceso dal capo: «Da solo» invia davvero
    export_blocked: bool = False  # cartella dei dati sincronizzata: niente file automatico


@router.get("/auto-send", response_model=AutoSendOut)
def read_auto_send(session: SessionDep, _: CurrentUser) -> AutoSendOut:
    """Impostazioni mostra «Invio automatico non ancora disponibile» se «Da solo» è acceso ma manca un pezzo."""
    return AutoSendOut(available=not gate.missing_pieces(), enabled=gate.auto_send_enabled(session),
                       export_blocked=export_blocked())


@router.put("", response_model=AppSettings)
def put_app_settings(body: AppSettingsIn, session: SessionDep, user: AdminUser) -> AppSettings:
    saved = update_settings(session, body.model_dump(exclude_unset=True), user.full_name or "")
    if "export_after_run" in body.model_fields_set and not saved.export_after_run:
        remove_exports(session)
    return saved


@router.post("/reset", response_model=AppSettings)
def reset_app_settings(body: AppSettingsResetIn, session: SessionDep, user: AdminUser) -> AppSettings:
    """«Ripristina predefiniti» di una sezione: mai chiavi, account o connettori."""
    saved = reset_section(session, body.section, user.full_name or "")
    if body.section == "candidature":
        remove_exports(session)
    return saved
