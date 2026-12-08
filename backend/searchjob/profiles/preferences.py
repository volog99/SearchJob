"""Preferenze di ricerca: tutte facoltative. Campo vuoto = nessun limite."""

from datetime import date
from typing import Annotated, Any, ClassVar, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class Support(BaseModel):
    """Sostegno al reddito attivo (spec Obblighi §4): dati privati, mai all'AI. Tutte le date facoltative."""

    kind: Literal["naspi", "adi"]
    domanda: date | None = None  # domanda (NASpI: vale come DID)
    inizio: date | None = None  # inizio della prestazione
    rinnovo: date | None = None  # domanda di rinnovo (ADI)
    pad: date | None = None  # firma del PAD del nucleo (ADI)
    attivabile: date | None = None  # dichiarato «attivabile» (ADI)
    psp: date | None = None  # firma del Patto di servizio al CPI
    servizi_sociali: date | None = None  # ultimo incontro con i servizi sociali (ADI)
    fine: date | None = None  # sostegno terminato


class Preferences(BaseModel):
    model_config = ConfigDict(extra="ignore")
    roles_wanted: list[str] = []
    roles_excluded: list[str] = []
    salary_min: float | None = None
    salary_max: float | None = None
    salary_unit: Literal["netto_mese", "ral"] = "netto_mese"
    include_no_salary: bool = True
    zone: str | None = None
    radius_km: int | None = None  # None = ovunque
    work_modes: list[Literal["sede", "ibrido", "remoto"]] = []
    travel_ok: bool | None = None
    contracts: list[str] = []
    schedules: list[str] = []
    sectors_wanted: list[str] = []
    sectors_excluded: list[str] = []
    companies_excluded: list[str] = []
    agencies_excluded: list[str] = []  # agenzie per il lavoro: dal catalogo o scritte a mano
    company_size: Literal["piccola", "media", "grande"] | None = None
    published_within_days: int | None = None
    exclude_missing_requirements: bool = False
    # tragitto (spec Tragitto reale §3): tutti facoltativi
    commute_mode: Literal["auto", "mezzi", "bici", "piedi"] | None = None
    fuel_per_100km: Annotated[float, Field(ge=0)] | None = None  # litri (o kWh) ogni 100 km
    fuel_type: Literal["benzina", "gasolio", "gpl", "metano", "elettrico"] | None = None  # vuoto = benzina
    fuel_price: Annotated[float, Field(ge=0)] | None = None  # € al litro (o al kWh); vuoto = media MASE
    transit_pass_eur: Annotated[float, Field(ge=0)] | None = None  # abbonamento mensile ai mezzi
    tolls_parking_eur: Annotated[float, Field(ge=0)] | None = None  # pedaggi e parcheggio al mese
    work_days_month: Annotated[int, Field(ge=1, le=31)] | None = None  # vuoto = 21
    max_travel_minutes: Annotated[int, Field(ge=1)] | None = None  # filtro «entro N minuti»
    sfl_attivo: bool | None = None  # Supporto Formazione e Lavoro (spec Fonti pubbliche §4)
    sfl_ultima_conferma: date | None = None
    # altri profili (F42): remoto, estero, livello, valuta; tutti facoltativi
    office_days_max: Annotated[int, Field(ge=0, le=5)] | None = None  # giorni in ufficio al massimo (ibrido)
    tz_diff_max: Annotated[int, Field(ge=0, le=12)] | None = None  # differenza di fuso massima, in ore
    countries: list[str] = []  # paesi dell'azienda
    legal_countries: list[str] = []  # paesi dove si può lavorare in regola
    hiring_types: list[Literal["dipendente", "estera", "b2b"]] = []  # dipendente in Italia, azienda estera/EOR, B2B
    vat_threshold: Annotated[float, Field(ge=0)] | None = None  # soglia annua della partita IVA
    level: Literal["junior", "intermedio", "senior"] | None = None
    currency: Annotated[str, Field(pattern=r"^[A-Z]{3}$")] | None = None  # valuta degli stipendi (ISO 4217)
    fx_rate: Annotated[float, Field(gt=0)] | None = None  # euro per unità di valuta
    fx_date: date | None = None  # giorno del cambio
    # corsi (spec funzioni utili §2.8): vuoto = tutti con il prezzo, nessun tetto, niente proposte settimanali
    courses_free_only: bool | None = None
    courses_budget_eur: Annotated[float, Field(ge=0)] | None = None
    courses_weekly: bool | None = None
    # dati che non vanno mai al provider AI (sostegno al reddito). L'iscrizione L. 68/99 sta nella cassaforte
    sostegni: list[Support] = []  # NASpI e ADI (spec Obblighi del disoccupato)
    PRIVATE: ClassVar[tuple[str, ...]] = ("sfl_attivo", "sfl_ultima_conferma", "sostegni", "courses_free_only",
                                          "courses_budget_eur", "courses_weekly")

    @field_validator("roles_wanted", "roles_excluded", "contracts", "schedules", "sectors_wanted",
                     "sectors_excluded", "companies_excluded", "agencies_excluded", "countries", "legal_countries",
                     mode="before")
    @classmethod
    def _split_old_text(cls, value: Any) -> Any:
        """Vecchi valori salvati come testo con le virgole (o vuoti) diventano elenchi."""
        if value is None:
            return []
        if isinstance(value, str):
            return [part.strip() for part in value.split(",") if part.strip()]
        return value

    @field_validator("currency", mode="before")
    @classmethod
    def _currency_upper(cls, value: Any) -> Any:
        return (value.strip().upper() or None) if isinstance(value, str) else value

    def for_ai(self) -> dict[str, Any]:
        """Preferenze per il provider AI: valori non predefiniti, senza i dati privati."""
        return self.model_dump(mode="json", exclude_defaults=True, exclude=set(self.PRIVATE))
