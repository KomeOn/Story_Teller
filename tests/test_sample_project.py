"""Checks for the canonical sample project's validity and reusability.

Example: run the sample project checks with::

    python -m pytest tests/test_sample_project.py -q
"""

from samples.sample_project import create_sample_project
from storage.database import DBConnection
from storage.repositories import ProjectRepository


def test_sample_project_satisfies_persistence_rules(tmp_path) -> None:
    """The canonical sample saves and reloads through the SQLite repository."""
    project = create_sample_project()
    connection = DBConnection(tmp_path / "sample.storydb").create_database()
    try:
        repository = ProjectRepository(connection)

        repository.save(project)

        assert repository.load(project.project_id) == project
    finally:
        connection.close()


def test_sample_project_demonstrates_independent_diversion_structure() -> None:
    """The sample has three diversion scenes and stable main-arc anchors."""
    project = create_sample_project()

    main_arc = next(arc for arc in project.arcs if arc.arcs_id == "arc-main")
    diversion_arc = next(arc for arc in project.arcs if arc.arcs_id == "arc-side")
    diversion = project.diversion_links[0]

    assert main_arc.scene_ids_in_order == ["scene-1", "scene-2", "scene-3"]
    assert diversion_arc.scene_ids_in_order == ["scene-4", "scene-5", "scene-6"]
    assert len(main_arc.scene_ids_in_order) >= 3
    assert len(diversion_arc.scene_ids_in_order) >= 3
    assert diversion.source_arc_id == main_arc.arcs_id
    assert diversion.destination_arc_id == diversion_arc.arcs_id
    assert diversion.entry_scene_id == "scene-1"
    assert diversion.return_scene_id == "scene-3"


def test_each_sample_factory_call_returns_independent_mutable_data() -> None:
    """Mutating one returned sample does not affect a later factory result."""
    first = create_sample_project()
    second = create_sample_project()

    first.scenes[0].scenes_prose = "Changed only in the first instance."
    first.project_tags.append("temporary")

    assert second.scenes[0].scenes_prose == "The bells rang over the river."
    assert "temporary" not in second.project_tags
