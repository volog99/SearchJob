"""Impostazioni → Fonti annunci → Limiti (spec Fonti intelligenti §8)."""

from dataclasses import asdict
from typing import Annotated

from fastapi import APIRouter
from pydantic import BaseModel, Field, field_validator

from searchjob.api.deps import AdminUser, CurrentUser, SessionDep
from searchjob.jobs.limits import limits, update_limits
from searchjob.jobs.webpolicy import host

router = APIRouter(prefix="/settings/sources-limits", tags=["app_settings"])


class LimitsOut(BaseModel):
    moderate_rate: bool
    confirm_cost: bool
    respect_robots: bool
    blocked_list: bool
    request_pace_seconds: float
    site_pace: dict[str, float]
    local_pages_per_run: int
    rendered_pages_per_run: int


class LimitsIn(BaseModel):
    moderate_rate: bool | None = None
    confirm_cost: bool | None = None
    respect_robots: bool | None = None
    blocked_list: bool | None = None
    request_pace_seconds: Annotated[float, Field(ge=0, le=120)] | None = None  # pausa tra richieste allo stesso sito
    site_pace: dict[str, Annotated[float, Field(ge=0, le=120)]] | None = None  # pausa di un sito, al posto della comune
    local_pages_per_run: Annotated[int, Field(ge=0, le=200)] | None = None  # 0: niente modello locale
    rendered_pages_per_run: Annotated[int, Field(ge=0, le=200)] | None = None  # 0: niente browser

    @field_validator("site_pace")
    @classmethod
    def _sites(cls, value: dict[str, float] | None) -> dict[str, float] | None:
        if value is None:
            return None
        names = {host(k if "//" in k else f"https://{k.strip()}"): v for k, v in value.items()}
        if "" in names:
            raise ValueError("Scrivi il sito, per esempio indeed.com")
        return names


@router.get("", response_model=LimitsOut)
def read_limits(session: SessionDep, _: CurrentUser) -> LimitsOut:
    return LimitsOut(**asdict(limits(session)))


@router.put("", response_model=LimitsOut)
def put_limits(body: LimitsIn, session: SessionDep, _: AdminUser) -> LimitsOut:
    changes = {k: v for k, v in body.model_dump(exclude_unset=True).items() if v is not None}
    return LimitsOut(**asdict(update_limits(session, changes)))
