"""Tests for the database package (Phase 2, migration step M1)."""

import uuid

from sqlalchemy import inspect

from packages.database import Base, User, VideoResult, get_engine, get_sessionmaker


def test_package_import_does_not_require_postgres_driver() -> None:
    # Importing succeeded at module level; creating a SQLite engine must work.
    engine = get_engine("sqlite:///:memory:")
    assert engine.dialect.name == "sqlite"


def test_schema_creates_on_sqlite_and_round_trips() -> None:
    url = "sqlite:///:memory:"
    Base.metadata.create_all(get_engine(url))
    session = get_sessionmaker(url)()
    try:
        user = User(email="a@example.com", username="a", password_hash="x")
        session.add(user)
        session.flush()
        video = VideoResult(user_id=user.id, prompt="p", extra={"quality": "hd"})
        session.add(video)
        session.commit()

        loaded = session.get(VideoResult, video.id)
        assert loaded is not None
        assert isinstance(loaded.id, uuid.UUID)
        assert loaded.extra == {"quality": "hd"}
        assert loaded.created_at is not None
        assert repr(loaded).startswith("<VideoResult ")
    finally:
        session.close()


def test_video_result_keeps_metadata_column_name() -> None:
    engine = get_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    columns = {c["name"] for c in inspect(engine).get_columns("video_results")}
    assert "metadata" in columns


def test_metadata_attribute_is_sqlalchemy_metadata() -> None:
    # Regression: a column named ``metadata`` used to shadow the MetaData object.
    assert VideoResult.metadata is Base.metadata


def test_sqlite_foreign_keys_enforced() -> None:
    engine = get_engine("sqlite:///:memory:")
    with engine.connect() as conn:
        assert conn.exec_driver_sql("PRAGMA foreign_keys").scalar() == 1
