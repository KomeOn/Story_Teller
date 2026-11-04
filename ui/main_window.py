"""Main application window coordinating project editing and the story panes."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFileDialog,
    QInputDialog,
    QMainWindow,
    QMessageBox,
    QSplitter,
)

from samples.sample_project import create_sample_project
from services.project_service import ProjectService
from services.story_editing_service import StoryEditingService
from ui.scene_editor import SceneEditorPane
from ui.scene_list import SceneListPane
from ui.story_graph import StoryGraphPane


class MainWindow(QMainWindow):
    """Coordinate editor, outline, graph, and the active local project."""

    def __init__(self, project=None, parent=None) -> None:
        """Initialize the window around a supplied or sample story project."""
        super().__init__(parent)
        self.project_service = ProjectService()
        self.project = project or create_sample_project()
        self.editing = StoryEditingService(self.project, self.project_service)
        self._has_unpersisted_changes = False
        self.setWindowTitle(f"Story Teller — {self.project.project_name}")
        self.resize(1440, 780)
        self._build_menu()
        self._build_workspace()

    def _build_menu(self) -> None:
        """Create project open, save, and save-as commands."""
        file_menu = self.menuBar().addMenu("&File")
        open_action = file_menu.addAction("&Open project…")
        open_action.triggered.connect(self.open_project)
        save_action = file_menu.addAction("&Save")
        save_action.setShortcut("Ctrl+S")
        save_action.triggered.connect(self.save_project)
        save_as_action = file_menu.addAction("Save &As…")
        save_as_action.triggered.connect(self.save_project_as)

    def _build_workspace(self) -> None:
        """Build the coordinated outline, editor, and graph panes."""
        splitter = QSplitter(Qt.Orientation.Horizontal)
        self.scene_list = SceneListPane(self.project)
        self.scene_editor = SceneEditorPane(self.project)
        self.story_graph = StoryGraphPane(self.project)
        self.scene_list.scene_selected.connect(self.scene_editor.load_scene)
        self.scene_list.scene_selected.connect(self.story_graph.focus_scene)
        self.story_graph.scene_selected.connect(self.scene_list.select_scene)
        self.story_graph.scene_selected.connect(self.scene_editor.load_scene)
        self.scene_editor.scene_changed.connect(self._save_prose)
        self.scene_editor.scene_renamed.connect(self._rename_scene)
        self.scene_list.add_scene_requested.connect(self.add_scene)
        self.scene_list.create_diversion_requested.connect(self.create_diversion)
        self.scene_list.set_return_requested.connect(self.set_return_point)
        self.scene_list.clear_return_requested.connect(self.clear_return_point)
        self.scene_list.reorder_scene_requested.connect(self.reorder_scene)
        splitter.addWidget(self.scene_list)
        splitter.addWidget(self.scene_editor)
        splitter.addWidget(self.story_graph)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setStretchFactor(2, 1)
        splitter.setSizes([300, 620, 480])
        self.setCentralWidget(splitter)
        current = self.scene_list.tree.currentItem()
        if current:
            scene_id = current.data(0, Qt.ItemDataRole.UserRole)
            self.scene_editor.load_scene(scene_id)
            self.story_graph.focus_scene(scene_id)

    def _save_prose(self, scene_id: str, prose: str) -> None:
        """Update prose in the project and report whether it reached disk."""
        try:
            previous = next(scene.scenes_prose for scene in self.project.scenes if scene.scenes_id == scene_id)
            self.editing.update_prose(scene_id, prose)
            persisted = self.project_service.current_project is not None
            if persisted:
                self._has_unpersisted_changes = False
            elif previous != prose:
                self._has_unpersisted_changes = True
            self.scene_editor.set_save_result(
                True,
                "Saved" if persisted else "In memory — use File > Save As",
            )
        except Exception as error:
            self._has_unpersisted_changes = True
            self.scene_editor.set_save_result(False, f"Save failed: {error}")

    def _rename_scene(self, scene_id: str, name: str) -> None:
        """Rename a scene and refresh every view, restoring the old title on error."""
        try:
            self.editing.rename_scene(scene_id, name)
            self._has_unpersisted_changes = self.project_service.current_project is None
            self._refresh_views(scene_id)
        except Exception as error:
            QMessageBox.warning(self, "Could not rename scene", str(error))
            scene = next(scene for scene in self.project.scenes if scene.scenes_id == scene_id)
            self._refresh_views(scene_id)
            self.scene_editor.title.setText(scene.scenes_name)

    def add_scene(self) -> None:
        """Prompt for an arc and title, then add and open a new scene."""
        item = self.scene_list.tree.currentItem()
        current_arc_id = None
        after_scene_id = None
        if item is not None:
            if item.data(0, Qt.ItemDataRole.UserRole) in self.scene_list._scenes_by_id:
                after_scene_id = item.data(0, Qt.ItemDataRole.UserRole)
                parent = item.parent()
                current_arc_id = parent.data(0, Qt.ItemDataRole.UserRole + 1) if parent else None
            elif item.data(0, Qt.ItemDataRole.UserRole) == "group":
                current_arc_id = item.data(0, Qt.ItemDataRole.UserRole + 1)
        labels = ["Unassigned"] + [f"{arc.arcs_name} ({arc.arcs_id})" for arc in self.project.arcs]
        selected_index = next(
            (index + 1 for index, arc in enumerate(self.project.arcs) if arc.arcs_id == current_arc_id),
            0,
        )
        choice, ok = QInputDialog.getItem(self, "Add scene", "Add to arc", labels, selected_index, False)
        if not ok:
            return
        if choice == "Unassigned":
            arc_id = None
            after_scene_id = None
        else:
            arc_id = self.project.arcs[labels.index(choice) - 1].arcs_id
            if arc_id != current_arc_id:
                after_scene_id = None
        name, ok = QInputDialog.getText(self, "New scene", "Scene title")
        if not ok:
            return
        try:
            scene = self.editing.create_scene(name, arc_id, after_scene_id)
            self._record_operation_saved_state()
            self._refresh_views(scene.scenes_id)
        except Exception as error:
            QMessageBox.warning(self, "Could not create scene", str(error))
            if after_scene_id:
                self._refresh_views(after_scene_id)

    def create_diversion(self, entry_scene_id: str) -> None:
        """Create a diversion that branches from the selected main-story scene."""
        name, ok = QInputDialog.getText(self, "Create diversion", "Diversion name")
        if not ok:
            return
        try:
            arc = self.editing.create_diversion(name, entry_scene_id)
            self._record_operation_saved_state()
            self._refresh_views(entry_scene_id)
        except Exception as error:
            QMessageBox.warning(self, "Could not create diversion", str(error))
            self._refresh_views(entry_scene_id)

    def set_return_point(self, diversion_arc_id: str, _scene_id: str) -> None:
        """Choose a valid later main-arc scene as a diversion's return point."""
        link = next(link for link in self.project.diversion_links if link.destination_arc_id == diversion_arc_id)
        main_arc = next(arc for arc in self.project.arcs if arc.arcs_id == link.source_arc_id)
        entry_index = main_arc.scene_ids_in_order.index(link.entry_scene_id)
        choices = [
            self._scene_label(scene_id)
            for scene_id in main_arc.scene_ids_in_order[entry_index + 1 :]
        ]
        if not choices:
            QMessageBox.information(self, "No return point available", "Add a later scene to the main arc first.")
            return
        choice, ok = QInputDialog.getItem(self, "Diversion return point", "Reconnect to", choices, 0, False)
        if not ok:
            return
        return_scene_id = choice.rsplit(" [", 1)[-1].rstrip("]")
        self._perform_edit(lambda: self.editing.set_return_point(diversion_arc_id, return_scene_id), link.entry_scene_id)

    def clear_return_point(self, diversion_arc_id: str) -> None:
        """Remove a diversion's optional return point while keeping its arc."""
        link = next(link for link in self.project.diversion_links if link.destination_arc_id == diversion_arc_id)
        self._perform_edit(lambda: self.editing.set_return_point(diversion_arc_id, None), link.entry_scene_id)

    def reorder_scene(self, arc_id: str, scene_id: str, new_index: int) -> None:
        """Move a scene to a new position within its own arc."""
        self._perform_edit(lambda: self.editing.reorder_scene(arc_id, scene_id, new_index), scene_id)

    def _perform_edit(self, operation, selected_scene_id: str) -> None:
        """Run a project edit, report validation errors, and refresh the panes."""
        try:
            operation()
            self._record_operation_saved_state()
            self._refresh_views(selected_scene_id)
        except Exception as error:
            QMessageBox.warning(self, "Could not update story", str(error))
            self._refresh_views(selected_scene_id)

    def _record_operation_saved_state(self) -> None:
        """Mark changes as pending only while the project has no database file."""
        self._has_unpersisted_changes = self.project_service.current_project is None

    def _refresh_views(self, selected_scene_id: str) -> None:
        """Rebuild the outline and graph and reopen the selected scene."""
        self.scene_list.refresh_project(selected_scene_id)
        self.story_graph.refresh_project(selected_scene_id)
        self.scene_editor.refresh_project(selected_scene_id)

    def _scene_label(self, scene_id: str) -> str:
        """Format a scene title with its stable ID for disambiguated dialogs."""
        scene = next(scene for scene in self.project.scenes if scene.scenes_id == scene_id)
        return f"{scene.scenes_name} [{scene_id}]"

    def save_project(self) -> bool:
        """Save the current project, asking for a destination if needed."""
        self.scene_editor.save_current()
        if self.project_service.current_project is None:
            return self.save_project_as()
        try:
            self.project_service.save(self.project)
            self._has_unpersisted_changes = False
            self.scene_editor.set_save_result(True, "Saved")
            return True
        except Exception as error:
            QMessageBox.critical(self, "Could not save project", str(error))
            return False

    def save_project_as(self) -> bool:
        """Choose a new SQLite project path and save the active project there."""
        self.scene_editor.save_current()
        path, _ = QFileDialog.getSaveFileName(
            self, "Save Story Teller project", "", "Story Teller project (*.storydb)"
        )
        if not path:
            return False
        destination = Path(path)
        if destination.suffix.lower() != ".storydb":
            destination = destination.with_suffix(".storydb")
        try:
            self.project_service.create(destination, self.project)
            self.editing = StoryEditingService(self.project, self.project_service)
            self._has_unpersisted_changes = False
            self.setWindowTitle(f"Story Teller — {self.project.project_name}")
            self.scene_editor.set_save_result(True, "Saved")
            return True
        except Exception as error:
            QMessageBox.critical(self, "Could not save project", str(error))
            return False

    def open_project(self) -> None:
        """Open a project file after resolving any unsaved in-memory changes."""
        if not self._resolve_unsaved_changes():
            return
        path, _ = QFileDialog.getOpenFileName(
            self, "Open Story Teller project", "", "Story Teller project (*.storydb)"
        )
        if not path:
            return
        try:
            project = self.project_service.open(path)
            self.project = project
            self.editing = StoryEditingService(project, self.project_service)
            self._has_unpersisted_changes = False
            self.setWindowTitle(f"Story Teller — {project.project_name}")
            self._build_workspace()
        except Exception as error:
            QMessageBox.critical(self, "Could not open project", str(error))

    def _resolve_unsaved_changes(self) -> bool:
        """Save, discard, or cancel before replacing or closing the project."""
        self.scene_editor.save_current()
        if not self._has_unpersisted_changes:
            return True
        choice = QMessageBox.question(
            self,
            "Unsaved project",
            "This project has changes that are not saved to a project file. Save them now?",
            QMessageBox.StandardButton.Save
            | QMessageBox.StandardButton.Discard
            | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Save,
        )
        if choice == QMessageBox.StandardButton.Save:
            return self.save_project()
        return choice == QMessageBox.StandardButton.Discard

    def closeEvent(self, event) -> None:
        """Save the active draft and close the database only when allowed."""
        self.scene_editor.save_current()
        if self._resolve_unsaved_changes():
            self.project_service.close()
            event.accept()
        else:
            event.ignore()
