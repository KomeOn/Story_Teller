"""Round-trip, transaction, and invalid-data tests for project persistence.

Example: run the repository persistence suite with::

    python -m pytest tests/test_persistence.py -q
"""

import sqlite3
from dataclasses import replace

import pytest

from domain.models import StoryProject
from samples.sample_project import create_sample_project
from storage.database import DBConnection
from storage.repositories import ProjectNotFoundError, ProjectRepository


def make_project() -> StoryProject:
    """Return the canonical project fixture used by the repository examples."""
    return create_sample_project()


@pytest.fixture
def repository(tmp_path):
    """Create a temporary project database for one persistence test."""
    connection = DBConnection(tmp_path / "test.storydb").create_database()
    yield ProjectRepository(connection)
    connection.close()


def test_save_and_load_round_trip_preserves_project(repository: ProjectRepository) -> None:
    """Saving and loading preserves the complete project model."""
    project = make_project()

    repository.save(project)
    loaded = repository.load(project.project_id)

    assert loaded == project


def test_save_replaces_existing_project_snapshot(repository: ProjectRepository) -> None:
    """A second save replaces the snapshot without retaining stale values."""
    project = make_project()
    repository.save(project)
    updated_scene = replace(project.scenes[0], scenes_prose="Revised prose.")
    updated_project = replace(
        project,
        project_name="The Ashen City: Revised",
        scenes=[updated_scene, *project.scenes[1:]],
    )

    repository.save(updated_project)

    assert repository.load(project.project_id) == updated_project


def test_invalid_edge_reference_is_rejected_without_changing_saved_project(
    repository: ProjectRepository,
) -> None:
    """Invalid scene references fail before changing an existing snapshot."""
    project = make_project()
    repository.save(project)
    invalid_edge = replace(project.edges[0], edge_to="missing-scene")
    invalid_project = replace(project, edges=[invalid_edge])

    with pytest.raises(ValueError, match="unknown target scene"):
        repository.save(invalid_project)

    assert repository.load(project.project_id) == project


def test_invalid_diversion_return_point_is_rejected(repository: ProjectRepository) -> None:
    """A return point at or before entry is rejected before any project is saved."""
    project = make_project()
    invalid_link = replace(project.diversion_links[0], return_scene_id="scene-1")
    invalid_project = replace(project, diversion_links=[invalid_link])

    with pytest.raises(ValueError, match="must come after"):
        repository.save(invalid_project)

    with pytest.raises(ProjectNotFoundError):
        repository.load(project.project_id)


def test_sql_failure_rolls_back_full_snapshot_replacement(
    repository: ProjectRepository,
) -> None:
    """A database error after inserts rolls back the prior complete snapshot."""
    project = make_project()
    repository.save(project)
    updated = replace(project, project_name="Partially written name")
    insert_contents = repository._insert_project_contents

    def fail_after_writing_contents(value: StoryProject) -> None:
        insert_contents(value)
        raise sqlite3.IntegrityError("forced failure after inserts")

    repository._insert_project_contents = fail_after_writing_contents

    with pytest.raises(RuntimeError, match="Could not save project"):
        repository.save(updated)

    repository._insert_project_contents = insert_contents
    assert repository.load(project.project_id) == project


def test_load_rejects_diversion_entry_outside_main_arc(
    repository: ProjectRepository,
) -> None:
    """Loading rejects an entry scene that is not in the source main arc."""
    project = make_project()
    repository.save(project)
    repository.connection.execute(
        "UPDATE diversion_links SET entry_scene_id = ? WHERE id = ?",
        ("scene-4", "link-side"),
    )
    repository.connection.commit()

    with pytest.raises(RuntimeError, match="entry scene must belong to the main arc"):
        repository.load(project.project_id)


def test_load_rejects_return_point_that_does_not_follow_entry(
    repository: ProjectRepository,
) -> None:
    """Loading rejects a stored return point that does not follow the entry."""
    project = make_project()
    repository.save(project)
    repository.connection.execute(
        "UPDATE diversion_links SET return_scene_id = ? WHERE id = ?",
        ("scene-1", "link-side"),
    )
    repository.connection.commit()

    with pytest.raises(RuntimeError, match="return scene must come after"):
        repository.load(project.project_id)


def test_load_rejects_diversion_arc_without_entry_link(
    repository: ProjectRepository,
) -> None:
    """Loading rejects a diversion arc whose entry link was removed."""
    project = make_project()
    repository.save(project)
    repository.connection.execute(
        "DELETE FROM diversion_links WHERE id = ?", ("link-side",)
    )
    repository.connection.commit()

    with pytest.raises(RuntimeError, match="Every diversion arc must have an entry link"):
        repository.load(project.project_id)


def test_load_rejects_malformed_dialogue_json(repository: ProjectRepository) -> None:
    """Malformed serialized dialogue is reported instead of silently ignored."""
    project = make_project()
    repository.save(project)
    repository.connection.execute(
        "UPDATE story_scenes SET dialogues_json = ? WHERE id = ?",
        ("{", "scene-1"),
    )
    repository.connection.commit()

    with pytest.raises(RuntimeError, match="Could not load a valid project"):
        repository.load(project.project_id)


def test_load_rejects_unsupported_stored_character_role(
    repository: ProjectRepository,
) -> None:
    """Loading rejects enum values outside the application's supported set."""
    project = make_project()
    repository.save(project)
    repository.connection.execute("PRAGMA ignore_check_constraints = ON")
    repository.connection.execute(
        "UPDATE characters SET role = ? WHERE id = ?",
        ("ALIEN", "character-mira"),
    )
    repository.connection.commit()

    with pytest.raises(RuntimeError, match="Unsupported stored character role"):
        repository.load(project.project_id)
