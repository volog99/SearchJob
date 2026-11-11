"""Indice FTS5 per la ricerca veloce: una tabella per tipo, con rowid uguale a quello della tabella d'origine,
tenuta allineata da trigger. Il testo sta nell'indice (annunci con campi JSON: niente contenuto esterno).
Usato dalla migrazione 0086, da `create_all` (test) e all'avvio (`rebuild`, dopo un ripristino)."""

from typing import Any

from sqlalchemy import event
from sqlmodel import SQLModel

# tipo → (tabella d'origine, titolo, resto del testo); `{p}` è «new.» nei trigger, vuoto nella ricostruzione
KINDS: dict[str, tuple[str, str, str]] = {
    "job": ("job", "coalesce(json_extract({p}data, '$.title'), '')",
            "coalesce(json_extract({p}data, '$.company'), '') || ' ' || coalesce(json_extract({p}data, '$.location'), '')"
            " || ' ' || coalesce(json_extract({p}data, '$.comune'), '')"
            " || ' ' || substr(coalesce(json_extract({p}data, '$.description'), ''), 1, 4000)"),
    "company": ("company", "coalesce({p}name, '')",
                "coalesce({p}municipality, '') || ' ' || coalesce({p}sector, '')"),
    "contact": ("contact", "coalesce({p}name, '')",
                "coalesce({p}company_name, '') || ' ' || coalesce({p}role, '')"),
}


def statements() -> list[str]:
    """Tabelle, trigger e ricostruzione, idempotenti."""
    out: list[str] = []
    for table, title, body in KINDS.values():
        fts = f"{table}_fts"
        new_t, new_b = title.format(p="new."), body.format(p="new.")
        out += [
            f"CREATE VIRTUAL TABLE IF NOT EXISTS {fts} USING fts5(title, body, "
            "tokenize = 'unicode61 remove_diacritics 2')",
            f"CREATE TRIGGER IF NOT EXISTS {fts}_ai AFTER INSERT ON {table} BEGIN "
            f"INSERT INTO {fts}(rowid, title, body) VALUES (new.rowid, {new_t}, {new_b}); END",
            f"CREATE TRIGGER IF NOT EXISTS {fts}_au AFTER UPDATE ON {table} BEGIN "
            f"DELETE FROM {fts} WHERE rowid = old.rowid; "
            f"INSERT INTO {fts}(rowid, title, body) VALUES (new.rowid, {new_t}, {new_b}); END",
            f"CREATE TRIGGER IF NOT EXISTS {fts}_ad AFTER DELETE ON {table} BEGIN "
            f"DELETE FROM {fts} WHERE rowid = old.rowid; END",
        ]
    return out + rebuild_statements()


def rebuild_statements() -> list[str]:
    out: list[str] = []
    for table, title, body in KINDS.values():
        out += [f"DELETE FROM {table}_fts",
                f"INSERT INTO {table}_fts(rowid, title, body) SELECT rowid, {title.format(p='')}, "
                f"{body.format(p='')} FROM {table}"]
    return out


def drop_statements() -> list[str]:
    return [f"DROP TABLE IF EXISTS {table}_fts" for table, _, _ in KINDS.values()]


def install(conn: Any) -> None:
    if conn.dialect.name != "sqlite":
        return  # altrove la ricerca ripiega su LIKE
    for sql in statements():
        conn.exec_driver_sql(sql)


def rebuild(conn: Any) -> None:
    """All'avvio: l'indice torna allineato anche dopo un ripristino del database (millisecondi)."""
    if conn.dialect.name != "sqlite":
        return
    for sql in rebuild_statements():
        conn.exec_driver_sql(sql)


@event.listens_for(SQLModel.metadata, "after_create")
def _after_create(_target: Any, conn: Any, **_kw: Any) -> None:
    install(conn)  # create_all dei test: stesse tabelle e trigger della migrazione


@event.listens_for(SQLModel.metadata, "before_drop")
def _before_drop(_target: Any, conn: Any, **_kw: Any) -> None:
    if conn.dialect.name == "sqlite":
        for sql in drop_statements():
            conn.exec_driver_sql(sql)
