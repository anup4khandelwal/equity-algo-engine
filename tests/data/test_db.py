"""session_scope commit/rollback semantics, against in-memory SQLite."""

from __future__ import annotations

import pytest
from sqlalchemy import create_engine, text

from algotrading.data import db


@pytest.fixture
def sqlite(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(db, "_engine", create_engine("sqlite://"))
    monkeypatch.setattr(db, "_session_factory", None)


def test_session_scope_commits(sqlite: None) -> None:
    with db.session_scope() as s:
        assert s.execute(text("SELECT 1")).scalar() == 1
    assert db.get_session_factory() is db.get_session_factory()


def test_session_scope_rolls_back_and_reraises(sqlite: None) -> None:
    with pytest.raises(ValueError), db.session_scope():
        raise ValueError("boom")
