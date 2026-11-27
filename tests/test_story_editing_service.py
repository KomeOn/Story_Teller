"""Application editing operations and persistence integration tests."""

import pytest

from domain.models import ArcType
from samples.sample_project import create_sample_project
from services.project_service import ProjectService
from services.story_editing_service import StoryEditingService


def test_scene_edits_and_created_scenes_survive_database_round_trip(tmp_path) -> None:
    """Persist prose, title, and arc membership and verify them after reload."""
    project = create_sample_project()
    persistence = ProjectService()
    database_path = tmp_path / "story.storydb"
    persistence.create(database_path, project)
    editing = StoryEditingService(project, persistence)

    editing.update_prose("scene-1", "Revised opening.")
    editing.rename_scene("scene-1", "A revised departure")
    new_scene = editing.create_scene("A new crossing scene", "arc-main", "scene-1")
    persistence.close()

    reopened = ProjectService()
    try:
        loaded = reopened.open(database_path)
        assert loaded.scenes[0].scenes_name == "A revised departure"
        assert loaded.scenes[0].scenes_prose == "Revised opening."
        main_arc = next(arc for arc in loaded.arcs if arc.arcs_id == "arc-main")
        assert main_arc.scene_ids_in_order == ["scene-1", new_scene.scenes_id, "scene-2", "scene-3"]
        assert any(scene.scenes_id == new_scene.scenes_id for scene in loaded.scenes)
    finally:
        reopened.close()


def test_dialogue_edits_survive_database_round_trip(tmp_path) -> None:
    """Persist structured speaker lines and verify them after reopening."""
    project = create_sample_project()
    persistence = ProjectService()
    database_path = tmp_path / "dialogue.storydb"
    persistence.create(database_path, project)
    editing = StoryEditingService(project, persistence)

    expected = [
        {"speaker": "Mira", "text": "We should go."},
        {"speaker": "Dira", "text": "Not yet."},
    ]
    editing.update_dialogues("scene-1", expected)
    persistence.close()

    reopened = ProjectService()
    try:
        loaded = reopened.open(database_path)
        scene = next(scene for scene in loaded.scenes if scene.scenes_id == "scene-1")
        assert scene.scenes_dialogues == expected
    finally:
        reopened.close()


def test_diversion_edits_keep_main_arc_sequence_independent(tmp_path) -> None:
    """Verify diversion operations preserve the main arc's scene sequence."""
    project = create_sample_project()
    persistence = ProjectService()
    persistence.create(tmp_path / "story.storydb", project)
    editing = StoryEditingService(project, persistence)
    main_arc = next(arc for arc in project.arcs if arc.arc_type is ArcType.MAIN)
    main_order = main_arc.scene_ids_in_order.copy()

    created = editing.create_diversion("A second route", "scene-2")
    new_scene = editing.create_scene("A side scene", created.arcs_id)
    editing.set_return_point(created.arcs_id, "scene-3")
    editing.reorder_scene(created.arcs_id, new_scene.scenes_id, 0)

    assert main_arc.scene_ids_in_order == main_order
    assert created.scene_ids_in_order == [new_scene.scenes_id]
    link = next(link for link in project.diversion_links if link.destination_arc_id == created.arcs_id)
    assert link.entry_scene_id == "scene-2"
    assert link.return_scene_id == "scene-3"
    persistence.close()


def test_invalid_edits_leave_project_unchanged() -> None:
    """Reject invalid scene and return-point edits without changing the project."""
    project = create_sample_project()
    editing = StoryEditingService(project)
    previous_title = project.scenes[0].scenes_name

    with pytest.raises(ValueError, match="cannot be empty"):
        editing.rename_scene("scene-1", "  ")
    with pytest.raises(ValueError, match="not found"):
        editing.update_prose("missing-scene", "text")
    with pytest.raises(ValueError, match="come after the diversion entry"):
        editing.set_return_point("arc-side", "scene-1")

    assert project.scenes[0].scenes_name == previous_title
    assert project.diversion_links[0].return_scene_id == "scene-3"


def test_failed_database_save_rolls_back_structural_edits() -> None:
    """Restore the project model when a structural edit cannot be saved."""
    class FailingPersistence:
        """Persistence double that simulates a failed database write."""

        current_project = object()

        def save(self, _project) -> None:
            """Raise the simulated storage failure."""
            raise RuntimeError("disk unavailable")

    project = create_sample_project()
    editing = StoryEditingService(project, FailingPersistence())
    arcs_before = project.arcs.copy()
    links_before = project.diversion_links.copy()

    with pytest.raises(RuntimeError, match="disk unavailable"):
        editing.create_diversion("Temporary route", "scene-1")

    assert project.arcs == arcs_before
    assert project.diversion_links == links_before
