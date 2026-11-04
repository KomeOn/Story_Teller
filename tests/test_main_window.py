"""UI integration checks for the project editing workflow."""

from PySide6.QtCore import Qt

from samples.sample_project import create_sample_project
from ui.main_window import MainWindow


def test_editor_updates_project_and_saved_database(qapp, tmp_path) -> None:
    """Verify editor changes reach the model and all visible scene views."""
    project = create_sample_project()
    window = MainWindow(project)
    try:
        window.scene_editor.load_scene("scene-1")
        window.scene_editor.editor.setPlainText("Edited in the integrated editor.")
        window.scene_editor.save_current()

        assert project.scenes[0].scenes_prose == "Edited in the integrated editor."
        assert window._has_unpersisted_changes

        database_path = tmp_path / "integrated.storydb"
        window.project_service.create(database_path, project)
        window.editing.update_prose("scene-1", project.scenes[0].scenes_prose)
        window._has_unpersisted_changes = False
        window.scene_editor.title.setText("Edited title")
        window.scene_editor._commit_title()
        assert project.scenes[0].scenes_name == "Edited title"
        assert window.scene_list._scenes_by_id["scene-1"].scenes_name == "Edited title"
        assert window.story_graph._nodes_by_scene_id["scene-1"][0].title == "Edited title"
    finally:
        window.project_service.close()
        window.close()


def test_new_scene_refreshes_outline_graph_and_editor(qapp) -> None:
    """Verify a newly added scene appears and opens in every pane."""
    project = create_sample_project()
    window = MainWindow(project)
    try:
        scene = window.editing.create_scene("Fresh scene", "arc-side")
        window._refresh_views(scene.scenes_id)

        assert scene.scenes_id in window.scene_list._scenes_by_id
        assert scene.scenes_id in window.story_graph._nodes_by_scene_id
        assert window.scene_editor._active_scene == scene.scenes_id
        assert window.scene_list.tree.currentItem().data(0, Qt.ItemDataRole.UserRole) == scene.scenes_id
    finally:
        window.close()
