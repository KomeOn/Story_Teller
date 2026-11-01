"""Application-service tests for create, open, save, and close workflows.

Example: run the project service suite with::

    python -m pytest tests/test_project_service.py -q
"""

from dataclasses import replace

import pytest

from samples.sample_project import create_sample_project
from services.project_service import ProjectService
from storage.database import DBConnection
from storage.repositories import ProjectNotFoundError


@pytest.fixture
def service():
    """Provide a service instance and release any active database after use."""
    instance = ProjectService()
    yield instance
    instance.close()


def test_create_save_close_and_reopen_round_trip(service, tmp_path) -> None:
    """Create, update, close, and reopen a project through the service API."""
    database_path = tmp_path / "ashen-city.storydb"
    project = create_sample_project()

    created = service.create(database_path, project)
    assert created is project
    assert service.current_project == project
    assert service.database_path == database_path

    updated_scene = replace(project.scenes[0], scenes_prose="Saved by the service.")
    updated_project = replace(
        project,
        project_name="The Ashen City: Saved",
        scenes=[updated_scene, *project.scenes[1:]],
    )
    service.save(updated_project)
    service.close()

    assert service.current_project is None
    assert service.database_path is None

    reopened = service.open(database_path)
    assert reopened == updated_project
    assert service.current_project == updated_project


def test_create_refuses_to_overwrite_existing_project(service, tmp_path) -> None:
    """A failed create leaves the already-open project's stored data unchanged."""
    database_path = tmp_path / "existing.storydb"
    original = create_sample_project()
    service.create(database_path, original)

    with pytest.raises(FileExistsError, match="already exists"):
        service.create(database_path, replace(original, project_name="Overwritten"))

    assert service.current_project is original
    service.save()
    service.close()

    reopened = ProjectService()
    try:
        assert reopened.open(database_path) == original
    finally:
        reopened.close()


def test_failed_open_keeps_the_current_project_active(service, tmp_path) -> None:
    """A failed attempt to open a missing path preserves the active session."""
    database_path = tmp_path / "active.storydb"
    project = create_sample_project()
    service.create(database_path, project)

    with pytest.raises(FileNotFoundError):
        service.open(tmp_path / "missing.storydb")

    assert service.current_project is project
    assert service.database_path == database_path
    service.save()


def test_open_rejects_database_without_a_saved_project(service, tmp_path) -> None:
    """Opening an initialized but empty database reports no stored project."""
    database_path = tmp_path / "empty.storydb"
    connection = DBConnection(database_path).create_database()
    connection.close()

    with pytest.raises(ProjectNotFoundError, match="No project is stored"):
        service.open(database_path)

    assert service.current_project is None
    assert service.database_path is None


def test_save_requires_an_active_project(service) -> None:
    """Saving without first creating or opening a project reports a clear error."""
    with pytest.raises(RuntimeError, match="No project database is open"):
        service.save(create_sample_project())
