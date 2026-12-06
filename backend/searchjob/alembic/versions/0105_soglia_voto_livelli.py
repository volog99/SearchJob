"""Soglia come voto (1-10), «Da solo» e livelli dei criteri (ridisegno R3).

Revision ID: 0105
Revises: 0104
"""

import json

import sqlalchemy as sa
from alembic import op

revision = '0105'
down_revision = '0104'
branch_labels = None
depends_on = None

# livelli di serie (copia di searchjob.jobs.levels: una migrazione non importa il codice che cambia dopo)
CRITERIA = {"w.ct": 2, "w.mode": 2, "w.lv": 1, "w.tu": 2, "w.tux": 2, "w.km": 3, "w.pay": 2, "w.req": 2,
            "w.fresh": 2, "w.ben": 2, "w.plus": 2, "w.exp": 2, "w.agz": 1, "w.ora": 2}
RELIABILITY = {"a.old": 2, "a.rep": 2, "a.min": 2, "a.gone": 2, "a.city": 2, "a.due": 2, "a.ld": 2,
               "a.nopay": 1, "a.vague": 1, "a.mail": 1}


def _vote(score: int | None) -> int:
    """floor(score/10 + 0.5) tra 1 e 10; vuoto = 7."""
    return 7 if score is None else max(1, min(10, (int(score) + 5) // 10))


def upgrade() -> None:
    with op.batch_alter_table('app_settings') as batch_op:
        batch_op.add_column(sa.Column('auto_apply', sa.Boolean(), nullable=False, server_default=sa.false()))
        batch_op.add_column(sa.Column('auto_apply_daily_cap', sa.Integer(), nullable=False, server_default='3'))
        batch_op.add_column(sa.Column('auto_apply_min_vote', sa.Integer(), nullable=False, server_default='8'))
        batch_op.add_column(sa.Column('criteria_levels', sa.JSON(), nullable=True,
                                      server_default=json.dumps(CRITERIA)))
        batch_op.add_column(sa.Column('reliability_levels', sa.JSON(), nullable=True,
                                      server_default=json.dumps(RELIABILITY)))
    conn = op.get_bind()
    # soglia salvata come punteggio (70) → voto (7); le proposte «soglia» già fatte portano lo stesso valore
    for row_id, old in conn.execute(sa.text("SELECT id, score_threshold FROM app_settings")).fetchall():
        conn.execute(sa.text("UPDATE app_settings SET score_threshold = :v WHERE id = :i"),
                     {"v": _vote(old), "i": row_id})
    for row_id, new_value, previous in conn.execute(sa.text(
            "SELECT id, new_value, previous_value FROM insight_proposal WHERE kind = 'soglia'")).fetchall():
        fixed = []
        for raw in (new_value, previous):
            data = json.loads(raw) if isinstance(raw, str) else raw
            if isinstance(data, dict) and isinstance(data.get("score_threshold"), int) and data["score_threshold"] > 10:
                data = {**data, "score_threshold": _vote(data["score_threshold"])}
            fixed.append(json.dumps(data) if data is not None else None)
        conn.execute(sa.text("UPDATE insight_proposal SET new_value = :n, previous_value = :p WHERE id = :i"),
                     {"n": fixed[0], "p": fixed[1], "i": row_id})


def downgrade() -> None:
    conn = op.get_bind()
    for row_id, vote in conn.execute(sa.text("SELECT id, score_threshold FROM app_settings")).fetchall():
        conn.execute(sa.text("UPDATE app_settings SET score_threshold = :v WHERE id = :i"),
                     {"v": 70 if vote is None else min(100, max(0, int(vote) * 10)), "i": row_id})
    # le proposte «soglia» tornano a punteggio (voto × 10) solo se il valore è ancora un voto (≤ 10)
    for row_id, new_value, previous in conn.execute(sa.text(
            "SELECT id, new_value, previous_value FROM insight_proposal WHERE kind = 'soglia'")).fetchall():
        fixed = []
        for raw in (new_value, previous):
            data = json.loads(raw) if isinstance(raw, str) else raw
            if isinstance(data, dict) and isinstance(data.get("score_threshold"), int) and data["score_threshold"] <= 10:
                data = {**data, "score_threshold": data["score_threshold"] * 10}
            fixed.append(json.dumps(data) if data is not None else None)
        conn.execute(sa.text("UPDATE insight_proposal SET new_value = :n, previous_value = :p WHERE id = :i"),
                     {"n": fixed[0], "p": fixed[1], "i": row_id})
    with op.batch_alter_table('app_settings') as batch_op:
        batch_op.drop_column('reliability_levels')
        batch_op.drop_column('criteria_levels')
        batch_op.drop_column('auto_apply_min_vote')
        batch_op.drop_column('auto_apply_daily_cap')
        batch_op.drop_column('auto_apply')
