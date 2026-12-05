"""Errore 10: elementi accumulati dentro una colonna JSON di un oggetto del database (`run.errors.append(…)`, anche
dopo un commit che lo ha fatto scadere) non vengono salvati: SQLAlchemy vede solo le assegnazioni. A ogni commit si
confronta il valore con quello letto: diverso e senza modifiche registrate = dato perso. Vale solo nei test
(`conftest.py::no_lost_json_changes`) e solo sui percorsi che i test eseguono."""

import copy
from typing import Any
from weakref import WeakKeyDictionary

from sqlalchemy import JSON, event, inspect
from sqlalchemy.orm import Session
from sqlmodel import SQLModel

lost: list[str] = []
_read: WeakKeyDictionary[Any, dict[str, Any]] = WeakKeyDictionary()  # stato dell'oggetto -> valori letti o scritti


def _json_keys(state: Any) -> list[str]:
    return [a.key for a in state.mapper.column_attrs if isinstance(a.columns[0].type, JSON)]


def _remember(state: Any, keys: list[str]) -> None:
    known = _read.setdefault(state, {})
    for key in keys:
        if key in state.dict:
            known[key] = copy.deepcopy(state.dict[key])


def _loaded(obj: Any, *_args: Any) -> None:
    state = inspect(obj)
    # solo ciò che arriva dal database: un valore già cambiato e non salvato non diventa il nuovo riferimento
    _remember(state, [k for k in _json_keys(state) if k not in state.committed_state
                      and not state.attrs[k].history.has_changes()])


def _flushed(session: Session, _context: Any) -> None:
    for obj in [*session.new, *session.dirty]:
        state = inspect(obj)
        _remember(state, [k for k in _json_keys(state) if obj in session.new or state.attrs[k].history.has_changes()])


def _committing(session: Session) -> None:
    for obj in [*session.identity_map.values()]:
        state = inspect(obj)
        for key, value in list(_read.get(state, {}).items()):
            if key in state.dict and state.dict[key] != value and not state.attrs[key].history.has_changes():
                lost.append(f"{type(obj).__name__}.{key}")
                _read[state][key] = copy.deepcopy(state.dict[key])  # segnalato una volta


def install() -> None:
    event.listen(SQLModel, "load", _loaded, propagate=True)
    event.listen(SQLModel, "refresh", _loaded, propagate=True)
    event.listen(Session, "after_flush", _flushed)
    event.listen(Session, "before_commit", _committing)
