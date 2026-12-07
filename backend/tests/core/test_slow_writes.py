"""Una scrittura che tiene il blocco di SQLite a lungo ferma tutte le altre: deve restare nel registro."""

import logging

import pytest
from sqlalchemy import create_engine, text

from searchjob.core.slow_writes import watch_writes


def _engine(tmp_path, seconds):
    engine = create_engine(f"sqlite:///{tmp_path / 'x.db'}")
    with engine.begin() as conn:
        conn.exec_driver_sql("CREATE TABLE segreto (v TEXT)")
    watch_writes(engine, seconds)
    return engine


@pytest.mark.parametrize("end", ["commit", "rollback"])
def test_slow_write_is_logged_without_values(tmp_path, caplog, end):
    with caplog.at_level(logging.WARNING), _engine(tmp_path, 0).connect() as conn:
        conn.execute(text("INSERT INTO segreto (v) VALUES (:v)"), {"v": "dato-riservato"})
        getattr(conn, end)()
    assert "INSERT INTO segreto" in caplog.text
    assert "dato-riservato" not in caplog.text


@pytest.mark.parametrize("begin", ["BEGIN IMMEDIATE", "BEGIN EXCLUSIVE"])
def test_explicit_lock_starts_the_clock(tmp_path, caplog, begin):
    with caplog.at_level(logging.WARNING), _engine(tmp_path, 0).connect() as conn:
        conn.exec_driver_sql(begin)
        conn.rollback()
    assert begin in caplog.text


def test_reads_and_quick_writes_are_silent(tmp_path, caplog):
    with caplog.at_level(logging.WARNING):
        with _engine(tmp_path, 0).connect() as conn:
            conn.execute(text("SELECT * FROM segreto"))
            conn.commit()
        quick = create_engine(f"sqlite:///{tmp_path / 'x.db'}")
        watch_writes(quick, 60)
        with quick.begin() as conn:
            conn.exec_driver_sql("DELETE FROM segreto")
    assert caplog.text == ""
