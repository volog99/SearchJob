"""Cache dei percorsi tra comuni: dati non personali, condivisi tra i profili (spec Tragitto reale §4)."""

from datetime import UTC, datetime

from sqlmodel import Field, SQLModel


def _now() -> datetime:
    return datetime.now(UTC)


class RouteCache(SQLModel, table=True):
    __tablename__ = "route_cache"

    origin_cc: str = Field(primary_key=True, max_length=4)  # codice catastale del comune (comuni.json non ha ISTAT)
    dest_cc: str = Field(primary_key=True, max_length=4)
    mode: str = Field(primary_key=True, max_length=8)  # auto | bici | piedi
    km: float
    minutes: float
    computed_at: datetime = Field(default_factory=_now)
