"""Preferenze di ricerca: tutte facoltative. Campo vuoto = nessun limite."""

from datetime import date
from typing import Any, ClassVar, Literal

from pydantic import BaseModel, ConfigDict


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
    company_size: Literal["piccola", "media", "grande"] | None = None
    published_within_days: int | None = None
    protected_categories: bool | None = None
    exclude_missing_requirements: bool = False
    sfl_attivo: bool | None = None  # Supporto Formazione e Lavoro (spec Fonti pubbliche §4)
    sfl_ultima_conferma: date | None = None
    # dati che non vanno mai al provider AI (sostegno al reddito, categorie protette)
    PRIVATE: ClassVar[tuple[str, ...]] = ("sfl_attivo", "sfl_ultima_conferma", "protected_categories")

    def for_ai(self) -> dict[str, Any]:
        """Preferenze per il provider AI: valori non predefiniti, senza i dati privati."""
        return self.model_dump(mode="json", exclude_defaults=True, exclude=set(self.PRIVATE))
