"""Main application window coordinating project editing and the story panes."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QSettings
from PySide6.QtWidgets import (
    QFileDialog,
    QInputDialog,
    QMainWindow,
    QMessageBox,
    QSplitter,
)

from domain.models import ArcType
from samples.sample_project import create_sample_project
from services.project_service import ProjectService
from services.manuscript_export import export_docx, export_markdown
from services.project_archive import export_project_archive, import_project_archive
from services.project_factory import create_new_project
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
        self.settings = QSettings("Story Teller", "Story Teller")
        if project is not None:
            self.project = project
        elif self.settings.value("open_sample_on_startup", False, type=bool):
            self.project = create_sample_project()
        else:
            self.project = create_new_project()
        self.editing = StoryEditingService(self.project, self.project_service)
        self._has_unpersisted_changes = False
        self.setWindowTitle(f"Story Teller — {self.project.project_name}")
        self.resize(1440, 780)
        self._build_menu()
        self._build_workspace()

    def _build_menu(self) -> None:
        """Create project, import, export, save, and save-as commands.

        Example: choose ``File > Export manuscript (DOCX)…`` to create a
        document with one section per arc and scenes in arc order.
        """
        file_menu = self.menuBar().addMenu("&File")
        new_action = file_menu.addAction("&New project")
        new_action.setShortcut("Ctrl+N")
        new_action.triggered.connect(self.new_project)
        open_action = file_menu.addAction("&Open project…")
        open_action.triggered.connect(self.open_project)
        save_action = file_menu.addAction("&Save")
        save_action.setShortcut("Ctrl+S")
        save_action.triggered.connect(self.save_project)
        save_as_action = file_menu.addAction("Save &As…")
        save_as_action.triggered.connect(self.save_project_as)
        file_menu.addSeparator()
        import_action = file_menu.addAction("Import project archive…")
        import_action.triggered.connect(self.import_project_archive)
        export_archive_action = file_menu.addAction("Export project archive…")
        export_archive_action.triggered.connect(self.export_project_archive)
        export_docx_action = file_menu.addAction("Export manuscript (DOCX)…")
        export_docx_action.triggered.connect(self.export_manuscript_docx)
        export_markdown_action = file_menu.addAction("Export manuscript (Markdown)…")
        export_markdown_action.triggered.connect(self.export_manuscript_markdown)

        settings_menu = self.menuBar().addMenu("&Settings")
        self.sample_startup_action = settings_menu.addAction("Open example project on startup")
        self.sample_startup_action.setCheckable(True)
        self.sample_startup_action.setChecked(
            self.settings.value("open_sample_on_startup", False, type=bool)
        )
        self.sample_startup_action.toggled.connect(self._set_sample_startup_preference)
        settings_menu.addSeparator()
        load_sample_action = settings_menu.addAction("Load example project now")
        load_sample_action.triggered.connect(self.load_example_project)

    def _set_sample_startup_preference(self, enabled: bool) -> None:
        """Persist whether future launches should open the sample story."""
        self.settings.setValue("open_sample_on_startup", enabled)

    def new_project(self) -> None:
        """Start a clean project after resolving unsaved work."""
        if not self._resolve_unsaved_changes():
            return
        self.project_service.close()
        self.project_service = ProjectService()
        self.project = create_new_project()
        self.editing = StoryEditingService(self.project, self.project_service)
        self._has_unpersisted_changes = False
        self.setWindowTitle(f"Story Teller — {self.project.project_name}")
        self._build_workspace()

    def load_example_project(self) -> None:
        """Replace the active project with the built-in sample after prompting."""
        if not self._resolve_unsaved_changes():
            return
        self.project_service.close()
        self.project_service = ProjectService()
        self.project = create_sample_project()
        self.editing = StoryEditingService(self.project, self.project_service)
        self._has_unpersisted_changes = False
        self.setWindowTitle(f"Story Teller — {self.project.project_name}")
        self._build_workspace()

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
        self.scene_editor.dialogues_changed.connect(self._save_dialogues)
        self.scene_editor.description_changed.connect(self._save_description)
        self.scene_editor.scene_renamed.connect(self._rename_scene)
        self.scene_list.add_scene_requested.connect(self.add_scene)
        self.scene_list.create_diversion_requested.connect(self.create_diversion)
        self.scene_list.rename_arc_requested.connect(self.rename_arc)
        self.scene_list.assign_scene_requested.connect(self.assign_scene_to_arc)
        self.scene_list.create_arc_from_unassigned_requested.connect(
            self.create_arc_from_unassigned_scene
        )
        self.scene_list.move_scene_to_arc_requested.connect(self.move_scene_to_arc)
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

    def _save_dialogues(self, scene_id: str, dialogues: list[dict[str, str]]) -> None:
        """Update structured dialogue and report whether it reached disk."""
        try:
            previous = next(scene.scenes_dialogues for scene in self.project.scenes if scene.scenes_id == scene_id)
            self.editing.update_dialogues(scene_id, dialogues)
            persisted = self.project_service.current_project is not None
            if persisted:
                self._has_unpersisted_changes = False
            elif previous != dialogues:
                self._has_unpersisted_changes = True
            self.scene_editor.set_save_result(
                True,
                "Saved" if persisted else "In memory — use File > Save As",
            )
        except Exception as error:
            self._has_unpersisted_changes = True
            self.scene_editor.set_save_result(False, f"Save failed: {error}")

    def _save_description(self, scene_id: str, description: str) -> None:
        """Persist the scene summary and refresh its outline and graph labels."""
        try:
            previous = next(
                scene.scenes_description for scene in self.project.scenes
                if scene.scenes_id == scene_id
            )
            self.editing.update_description(scene_id, description)
            persisted = self.project_service.current_project is not None
            if persisted:
                self._has_unpersisted_changes = False
            elif previous != description:
                self._has_unpersisted_changes = True
            self.scene_list.update_scene_description(scene_id, description)
            self.story_graph.update_scene_description(scene_id, description)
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
        create_diversion_label = "Create new diversion arc…"
        labels = ["Unassigned", create_diversion_label] + [
            f"{arc.arcs_name} ({arc.arcs_id})" for arc in self.project.arcs
        ]
        selected_index = next(
            (index + 2 for index, arc in enumerate(self.project.arcs) if arc.arcs_id == current_arc_id),
            0,
        )
        choice, ok = QInputDialog.getItem(self, "Add scene", "Add to arc", labels, selected_index, False)
        if not ok:
            return
        if choice == "Unassigned":
            arc_id = None
            after_scene_id = None
        elif choice == create_diversion_label:
            main_arc = next(
                (arc for arc in self.project.arcs if arc.arc_type is ArcType.MAIN),
                None,
            )
            if main_arc is None or not main_arc.scene_ids_in_order:
                QMessageBox.information(
                    self,
                    "Add a main-story scene first",
                    "A diversion must branch from a scene in Main story. Add a scene to Main story first, then create the diversion.",
                )
                return
            diversion_name, ok = QInputDialog.getText(
                self, "Create diversion", "Diversion name"
            )
            if not ok or not diversion_name.strip():
                return
            entry_choices = [
                self._scene_label(scene_id) for scene_id in main_arc.scene_ids_in_order
            ]
            entry_index = main_arc.scene_ids_in_order.index(after_scene_id) if after_scene_id in main_arc.scene_ids_in_order else 0
            entry_choice, ok = QInputDialog.getItem(
                self, "Choose diversion entry", "Branch from", entry_choices, entry_index, False
            )
            if not ok:
                return
            entry_scene_id = entry_choice.rsplit(" [", 1)[-1].rstrip("]")
            arc_id = None
            after_scene_id = None
        else:
            arc_id = self.project.arcs[labels.index(choice) - 2].arcs_id
            if arc_id != current_arc_id:
                after_scene_id = None
        name, ok = QInputDialog.getText(self, "New scene", "Scene title")
        if not ok:
            return
        try:
            if choice == create_diversion_label:
                _arc, scene = self.editing.create_diversion_with_scene(
                    diversion_name, entry_scene_id, name
                )
                self._record_operation_saved_state()
                self._refresh_views(scene.scenes_id)
                return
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

    def rename_arc(self, arc_id: str) -> None:
        """Prompt for a new arc name and refresh the outline and narrative map."""
        arc = next((arc for arc in self.project.arcs if arc.arcs_id == arc_id), None)
        if arc is None:
            return
        name, ok = QInputDialog.getText(
            self, "Rename arc", "Arc name", text=arc.arcs_name
        )
        if not ok:
            return
        try:
            self.editing.rename_arc(arc_id, name)
            self._record_operation_saved_state()
            self._refresh_views(self.scene_editor._active_scene)
        except Exception as error:
            QMessageBox.warning(self, "Could not rename arc", str(error))
            self._refresh_views(self.scene_editor._active_scene)

    def assign_scene_to_arc(self, scene_id: str) -> None:
        """Choose an arc for an unassigned scene and persist the assignment."""
        if not self.project.arcs:
            QMessageBox.information(self, "No arcs available", "Create an arc before assigning this scene.")
            return
        choices = [f"{arc.arcs_name} ({arc.arcs_id})" for arc in self.project.arcs]
        choice, ok = QInputDialog.getItem(self, "Assign scene to arc", "Arc", choices, 0, False)
        if not ok:
            return
        arc_id = self.project.arcs[choices.index(choice)].arcs_id
        self._perform_edit(lambda: self.editing.assign_scene_to_arc(arc_id, scene_id), scene_id)

    def move_scene_to_arc(self, source_arc_id: str, scene_id: str) -> None:
        """Choose a destination arc and move the selected scene into it."""
        arcs = [arc for arc in self.project.arcs if arc.arcs_id != source_arc_id]
        if not arcs:
            QMessageBox.information(self, "No other arcs", "Create another arc before moving this scene.")
            return
        choices = [f"{arc.arcs_name} ({arc.arcs_id})" for arc in arcs]
        choice, ok = QInputDialog.getItem(self, "Move scene to arc", "Destination arc", choices, 0, False)
        if not ok:
            return
        destination_arc_id = arcs[choices.index(choice)].arcs_id
        self._perform_edit(
            lambda: self.editing.move_scene_to_arc(
                source_arc_id, destination_arc_id, scene_id
            ),
            scene_id,
        )

    def create_arc_from_unassigned_scene(self, scene_id: str) -> None:
        """Create a diversion arc and move the selected unassigned scene into it."""
        main_arc = next(
            (arc for arc in self.project.arcs if arc.arc_type is ArcType.MAIN), None
        )
        if main_arc is None or not main_arc.scene_ids_in_order:
            QMessageBox.information(
                self,
                "Add a main-story scene first",
                "A new diversion arc must branch from a scene in Main story. Add a main-story scene first.",
            )
            return
        name, ok = QInputDialog.getText(
            self, "Create new arc", "Diversion arc name"
        )
        if not ok or not name.strip():
            return
        entry_choices = [self._scene_label(item) for item in main_arc.scene_ids_in_order]
        entry_choice, ok = QInputDialog.getItem(
            self, "Choose arc entry", "Branch from", entry_choices, 0, False
        )
        if not ok:
            return
        entry_scene_id = entry_choice.rsplit(" [", 1)[-1].rstrip("]")
        self._perform_edit(
            lambda: self.editing.create_diversion_with_existing_scene(
                name, entry_scene_id, scene_id
            ),
            scene_id,
        )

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
        previous_name = self.project.project_name
        try:
            self.project.project_name = destination.stem
            self.project_service.create(destination, self.project)
            self.editing = StoryEditingService(self.project, self.project_service)
            self._has_unpersisted_changes = False
            self.setWindowTitle(f"Story Teller — {self.project.project_name}")
            self.scene_list.project_title.setText(self.project.project_name)
            self.scene_editor.set_save_result(True, "Saved")
            return True
        except Exception as error:
            self.project.project_name = previous_name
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
            if project.project_name.strip().casefold() in {"", "untitled story"}:
                project.project_name = Path(path).stem
            self.project = project
            self.editing = StoryEditingService(project, self.project_service)
            self._has_unpersisted_changes = False
            self.setWindowTitle(f"Story Teller — {project.project_name}")
            self._build_workspace()
        except Exception as error:
            QMessageBox.critical(self, "Could not open project", str(error))

    def export_manuscript_docx(self) -> None:
        """Choose a DOCX path and export the current project's manuscript.

        Example: invoking this action for ``The Ashen City`` writes the main
        and diversion arcs as separate ordered sections in the chosen DOCX.
        """
        path, _ = QFileDialog.getSaveFileName(
            self, "Export manuscript as DOCX", f"{self.project.project_name}.docx",
            "Word document (*.docx)",
        )
        if not path:
            return
        destination = Path(path)
        if destination.suffix.lower() != ".docx":
            destination = destination.with_suffix(".docx")
        try:
            self.scene_editor.save_current()
            export_docx(self.project, destination)
            QMessageBox.information(self, "Manuscript exported", f"Saved to:\n{destination}")
        except Exception as error:
            QMessageBox.critical(self, "Could not export manuscript", str(error))

    def export_manuscript_markdown(self) -> None:
        """Choose a Markdown path and export arcs in their saved order.

        Example: each arc is a second-level heading and each scene a
        third-level heading in the resulting UTF-8 Markdown file.
        """
        path, _ = QFileDialog.getSaveFileName(
            self, "Export manuscript as Markdown", f"{self.project.project_name}.md",
            "Markdown (*.md)",
        )
        if not path:
            return
        destination = Path(path)
        if destination.suffix.lower() != ".md":
            destination = destination.with_suffix(".md")
        try:
            self.scene_editor.save_current()
            export_markdown(self.project, destination)
            QMessageBox.information(self, "Manuscript exported", f"Saved to:\n{destination}")
        except Exception as error:
            QMessageBox.critical(self, "Could not export manuscript", str(error))

    def export_project_archive(self) -> None:
        """Export the entire project to a versioned ``.storyzip`` archive.

        Example: use this to transfer a project with all arcs, prose, IDs,
        characters, tags, and narrative relationships to another installation.
        """
        path, _ = QFileDialog.getSaveFileName(
            self, "Export Story Teller project", f"{self.project.project_name}.storyzip",
            "Story Teller project archive (*.storyzip)",
        )
        if not path:
            return
        destination = Path(path)
        if destination.suffix.lower() != ".storyzip":
            destination = destination.with_suffix(".storyzip")
        try:
            self.scene_editor.save_current()
            export_project_archive(self.project, destination)
            QMessageBox.information(self, "Project archive exported", f"Saved to:\n{destination}")
        except Exception as error:
            QMessageBox.critical(self, "Could not export project archive", str(error))

    def import_project_archive(self) -> None:
        """Import an archive as the active in-memory project after confirmation.

        The imported project is not written over the current ``.storydb``;
        use Save As to choose a new database path. Invalid archives leave the
        active project untouched.
        """
        if not self._resolve_unsaved_changes():
            return
        path, _ = QFileDialog.getOpenFileName(
            self, "Import Story Teller project", "",
            "Story Teller project archive (*.storyzip)",
        )
        if not path:
            return
        choice = QMessageBox.question(
            self, "Replace active project?",
            "Importing this archive replaces the project currently shown in the window. Continue?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )
        if choice != QMessageBox.StandardButton.Yes:
            return
        try:
            project = import_project_archive(path)
        except Exception as error:
            QMessageBox.critical(self, "Could not import project archive", str(error))
            return
        self.project_service.close()
        self.project_service = ProjectService()
        self.project = project
        self.editing = StoryEditingService(project, self.project_service)
        self._has_unpersisted_changes = True
        self.setWindowTitle(f"Story Teller — {project.project_name}")
        self._build_workspace()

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
