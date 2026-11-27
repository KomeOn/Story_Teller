"""UI integration checks for the project editing workflow."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFileDialog, QMessageBox

from samples.sample_project import create_sample_project
from ui.main_window import MainWindow
from services.project_archive import export_project_archive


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


def test_editor_adds_and_saves_character_dialogue(qapp) -> None:
    """Expose character names as speaker choices and save dialogue rows."""
    project = create_sample_project()
    window = MainWindow(project)
    try:
        window.scene_editor.load_scene("scene-1")
        initial_rows = window.scene_editor.dialogue_table.rowCount()
        window.scene_editor.add_dialogue_button.click()
        row = window.scene_editor.dialogue_table.rowCount() - 1
        speaker = window.scene_editor.dialogue_table.cellWidget(row, 0)
        assert speaker.isEditable()
        assert speaker.findText("Mira") >= 0
        speaker.setCurrentText("Mira")
        window.scene_editor.dialogue_table.item(row, 1).setText("We should go.")
        window.scene_editor.save_current()

        assert window.project.scenes[0].scenes_dialogues[initial_rows] == {
            "speaker": "Mira",
            "text": "We should go.",
        }
    finally:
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


def test_export_actions_write_selected_formats(qapp, tmp_path, monkeypatch) -> None:
    """File menu export commands write the selected manuscript formats."""
    window = MainWindow(create_sample_project())
    destinations = iter([str(tmp_path / "story.docx"), str(tmp_path / "story.md"), str(tmp_path / "story.storyzip")])
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *args, **kwargs: (next(destinations), ""))
    monkeypatch.setattr(QMessageBox, "information", lambda *args, **kwargs: QMessageBox.StandardButton.Ok)
    try:
        window.export_manuscript_docx()
        window.export_manuscript_markdown()
        window.export_project_archive()
        assert (tmp_path / "story.docx").exists()
        assert (tmp_path / "story.md").exists()
        assert (tmp_path / "story.storyzip").exists()
    finally:
        window.close()


def test_import_archive_replaces_active_project_as_unsaved(qapp, tmp_path, monkeypatch) -> None:
    """Successful archive import refreshes all panes and awaits Save As."""
    archive = tmp_path / "import.storyzip"
    imported_project = create_sample_project()
    imported_project.project_name = "Imported Story"
    export_project_archive(imported_project, archive)
    window = MainWindow(create_sample_project())
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args, **kwargs: (str(archive), ""))
    monkeypatch.setattr(QMessageBox, "question", lambda *args, **kwargs: QMessageBox.StandardButton.Yes)
    try:
        window.import_project_archive()
        assert window.project.project_name == "Imported Story"
        assert window._has_unpersisted_changes
        assert window.project_service.current_project is None
        assert window.scene_editor._active_scene == "scene-1"
    finally:
        window._has_unpersisted_changes = False
        window.project_service.close()
        window.close()


def test_import_invalid_archive_keeps_active_project(qapp, tmp_path, monkeypatch) -> None:
    """A malformed archive leaves the current model and views in place."""
    archive = tmp_path / "invalid.storyzip"
    archive.write_text("not a zip", encoding="utf-8")
    window = MainWindow(create_sample_project())
    original = window.project
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args, **kwargs: (str(archive), ""))
    monkeypatch.setattr(QMessageBox, "question", lambda *args, **kwargs: QMessageBox.StandardButton.Yes)
    monkeypatch.setattr(QMessageBox, "critical", lambda *args, **kwargs: QMessageBox.StandardButton.Ok)
    try:
        window.import_project_archive()
        assert window.project is original
    finally:
        window.close()
