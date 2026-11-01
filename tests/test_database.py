"""Tests for database creation, opening, schema versions, and validation.

Example: run just this database lifecycle suite with::

    python -m pytest tests/test_database.py -q
"""

import sqlite3

import pytest

from storage.database import DBConnection


@pytest.fixture
def initialized_database(tmp_path):
    """Create a fresh schema-v1 database and close it after each test."""
    path = tmp_path / "sample.storydb"
    manager = DBConnection(path)
    connection = manager.create_database()
    yield manager, connection
    connection.close()


def test_create_database_initializes_schema_version_and_foreign_keys(
    initialized_database,
) -> None:
    """Creation sets the supported version, enables foreign keys, and validates."""
    manager, connection = initialized_database

    assert manager.get_schema_version(connection) == DBConnection.SCHEMA_VERSION
    assert connection.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    manager.validate_database(connection)


def test_create_database_refuses_to_overwrite_existing_file(
    initialized_database,
) -> None:
    """Creation must leave an existing database intact."""
    manager, connection = initialized_database

    with pytest.raises(FileExistsError, match="already exists"):
        manager.create_database()

    assert manager.get_schema_version(connection) == DBConnection.SCHEMA_VERSION


def test_failed_creation_removes_partial_database_file(tmp_path) -> None:
    """A failed schema initialization removes the partial file it created."""
    path = tmp_path / "cannot-initialize.storydb"
    manager = DBConnection(path)
    manager.schema_path = tmp_path / "missing-schema.sql"

    with pytest.raises(RuntimeError, match="Could not create project database"):
        manager.create_database()

    assert not path.exists()


def test_connect_existing_rejects_missing_path_without_creating_it(tmp_path) -> None:
    """Opening a missing path reports not-found without creating a file."""
    path = tmp_path / "missing.storydb"
    manager = DBConnection(path)

    with pytest.raises(FileNotFoundError, match="Project database not found"):
        manager.connect_existing()

    assert not path.exists()


def test_connect_existing_opens_and_validates_created_database(
    initialized_database,
) -> None:
    """An existing current-version database reopens with required pragmas."""
    manager, connection = initialized_database
    connection.close()

    opened = manager.connect_existing()
    try:
        assert manager.get_schema_version(opened) == DBConnection.SCHEMA_VERSION
        assert opened.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    finally:
        opened.close()


def test_connect_existing_rejects_newer_schema_version(
    initialized_database,
) -> None:
    """A database from a newer app version is rejected without migration."""
    manager, connection = initialized_database
    connection.execute("PRAGMA user_version = 2")
    connection.commit()
    connection.close()

    with pytest.raises(RuntimeError, match="newer than the supported version"):
        manager.connect_existing()


def test_connect_existing_rejects_unversioned_database_without_migration(
    initialized_database,
) -> None:
    """An unversioned database is rejected when no migration path exists."""
    manager, connection = initialized_database
    connection.execute("PRAGMA user_version = 0")
    connection.commit()
    connection.close()

    with pytest.raises(RuntimeError, match="No supported migration path"):
        manager.connect_existing()


def test_validate_database_detects_missing_schema_index(
    initialized_database,
) -> None:
    """Validation compares required indexes as part of the schema signature."""
    manager, connection = initialized_database
    connection.execute("DROP INDEX idx_story_edges_target")
    connection.commit()

    with pytest.raises(RuntimeError, match="schema does not match"):
        manager.validate_database(connection)


def test_validate_database_detects_foreign_key_violations(
    initialized_database,
) -> None:
    """Validation catches orphan rows even if they were inserted with FKs off."""
    manager, connection = initialized_database
    connection.execute("PRAGMA foreign_keys = OFF")
    connection.execute(
        "INSERT INTO story_scenes (id, project_id, name, description) "
        "VALUES ('orphan-scene', 'missing-project', 'Orphan', 'Invalid')"
    )
    connection.commit()

    with pytest.raises(RuntimeError, match="foreign-key violations"):
        manager.validate_database(connection)


def test_database_migrate_accepts_same_version_and_rejects_unavailable_path(
    initialized_database,
) -> None:
    """Migration is a no-op for v1-to-v1 and rejects unsupported transitions."""
    manager, connection = initialized_database

    manager.database_migrate(connection, 1, 1)
    with pytest.raises(RuntimeError, match="No supported migration path"):
        manager.database_migrate(connection, 0, 1)


def test_connect_existing_rejects_non_sqlite_file(tmp_path) -> None:
    """A readable text file is rejected as a malformed SQLite database."""
    path = tmp_path / "not-a-database.storydb"
    path.write_text("not sqlite", encoding="utf-8")
    manager = DBConnection(path)

    with pytest.raises(
        RuntimeError, match="Could not read the database schema version"
    ) as error:
        manager.connect_existing()
    assert isinstance(error.value.__cause__, sqlite3.DatabaseError)
