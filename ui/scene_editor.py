"""Prose editor pane for one scene in a StoryProject.

The pane is initialized with the project, then navigated with stable scene IDs.
It keeps draft text in memory for the lifetime of the widget and emits
``scene_changed(scene_id, prose)`` when the active draft is saved.

Example::

    from PySide6.QtWidgets import QApplication

    from samples.sample_project import create_sample_project
    from ui.scene_editor import SceneEditorPane

    app = QApplication([])
    project = create_sample_project()
    editor = SceneEditorPane(project)
    editor.load_scene("scene-1")  # IDs, rather than scene titles, select scenes.
    editor.show()
    app.exec()
"""

from __future__ import annotations

import re

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QTextEdit,
    QToolButton,
    QVBoxLayout,
    QWidget,
)
from domain.models import StoryProject


class SceneEditorPane(QWidget):
    """Drafting controls and prose content for the selected project scene.

    The editor indexes scenes by stable ID. Text changes stay in this widget's
    in-memory draft map and are emitted through :attr:`scene_changed` when a
    draft is saved; persistence is managed outside this pane.
    """

    scene_changed = Signal(str, str)
    scene_renamed = Signal(str, str)

    def __init__(self, project: StoryProject, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.project = project
        self._scenes_by_id = {scene.scenes_id: scene for scene in project.scenes}
        self._active_scene = ""
        self._drafts = {
            scene.scenes_id: scene.scenes_prose for scene in project.scenes
        }
        self._build_ui()

    def _build_ui(self) -> None:
        """Create the plain-text drafting controls and editor layout."""
        self.setObjectName("sceneEditorPane")
        self.setMinimumWidth(470)
        self.setStyleSheet(
            """
            QWidget#sceneEditorPane { background: #1c212a; color: #e8edf5; }
            QLabel#breadcrumb { color: #8e98a7; font-size: 11px; }
            QLineEdit#sceneTitle {
                background: transparent; border: none; color: #f5f8fc;
                font-size: 25px; font-weight: 700; padding: 3px 0 6px 0;
            }
            QLineEdit#sceneTitle:focus { border-bottom: 1px solid #4f9cf9; }
            QComboBox {
                background: #252c37; border: 1px solid #343d4b; border-radius: 6px;
                color: #cbd5e1; padding: 5px 9px;
            }
            QTextEdit {
                background: #1c212a; border: none; color: #e1e7ef;
                font-family: Georgia, 'Times New Roman', serif; font-size: 16px;
                line-height: 1.55; padding: 14px 30px;
            }
            QToolButton { color: #b9c3d0; border: none; border-radius: 5px; padding: 5px 8px; }
            QToolButton:hover, QToolButton:checked { background: #2d4665; color: #ffffff; }
            QPushButton#statusButton { color: #8ec2ff; background: transparent; border: none; padding: 5px; }
            QLabel#wordCount { color: #8e98a7; font-size: 11px; }
            """
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 20, 28, 14)
        layout.setSpacing(8)

        top_row = QHBoxLayout()
        self.breadcrumb = QLabel("Select a scene to begin")
        self.breadcrumb.setObjectName("breadcrumb")
        top_row.addWidget(self.breadcrumb)
        top_row.addStretch()
        layout.addLayout(top_row)

        self.title = QLineEdit()
        self.title.setObjectName("sceneTitle")
        self.title.setPlaceholderText("Untitled scene")
        self.title.editingFinished.connect(self._commit_title)
        layout.addWidget(self.title)

        toolbar = QHBoxLayout()
        toolbar.setSpacing(2)
        toolbar.addStretch()
        self.save_button = QToolButton()
        self.save_button.setText("Save")
        self.save_button.clicked.connect(self.save_current)
        toolbar.addWidget(self.save_button)
        self.focus_button = QToolButton()
        self.focus_button.setText("Focus")
        self.focus_button.setToolTip("Focus the drafting area")
        self.focus_button.clicked.connect(self.editor_focus)
        toolbar.addWidget(self.focus_button)
        layout.addLayout(toolbar)

        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setStyleSheet("color: #303846;")
        layout.addWidget(line)

        self.editor = QTextEdit()
        self.editor.setPlaceholderText("Begin writing this scene…")
        self.editor.setAcceptRichText(False)
        self.editor.textChanged.connect(self._on_text_changed)
        layout.addWidget(self.editor, stretch=1)

        footer = QHBoxLayout()
        self.word_count = QLabel("0 words")
        self.word_count.setObjectName("wordCount")
        footer.addWidget(self.word_count)
        footer.addStretch()
        self.save_state = QLabel("Saved locally")
        self.save_state.setObjectName("wordCount")
        footer.addWidget(self.save_state)
        layout.addLayout(footer)

    def load_scene(self, scene_id: str) -> None:
        """Show the requested scene while retaining unsaved UI-only drafts."""
        scene = self._scenes_by_id.get(scene_id)
        if scene is None:
            return
        if scene_id == self._active_scene:
            return
        self._save_current_draft()
        self._active_scene = scene_id
        self.breadcrumb.setText(scene.scenes_description)
        self.title.setText(scene.scenes_name)
        self.editor.blockSignals(True)
        self.editor.setPlainText(self._drafts.get(scene_id, ""))
        self.editor.blockSignals(False)
        self._update_word_count()
        self.save_state.setText("Saved")

    def editor_focus(self) -> None:
        """Move keyboard focus to the prose editor."""
        self.editor.setFocus()

    def _on_text_changed(self) -> None:
        self._update_word_count()
        self.save_state.setText("Unsaved changes")

    def _commit_title(self) -> None:
        """Validate and emit a changed title for the active scene."""
        if not self._active_scene:
            return
        scene = self._scenes_by_id[self._active_scene]
        title = self.title.text().strip()
        if not title:
            self.title.setText(scene.scenes_name)
            return
        if title != scene.scenes_name:
            self.scene_renamed.emit(self._active_scene, title)
        self.save_current()

    def save_current(self) -> None:
        """Ask the application layer to persist the current scene prose."""
        self._save_current_draft()

    def set_save_result(self, success: bool, message: str = "") -> None:
        """Display the save outcome supplied by the application layer."""
        if success:
            self.save_state.setText(message or "Saved")
        else:
            self.save_state.setText(message or "Save failed")

    def refresh_project(self, selected_scene_id: str | None = None) -> None:
        """Refresh scene references after the application changes project data."""
        active = selected_scene_id or self._active_scene
        # Capture and emit the visible draft before rebuilding the cache from
        # the model, which may still contain older prose than the editor.
        self._save_current_draft()
        self._scenes_by_id = {scene.scenes_id: scene for scene in self.project.scenes}
        self._drafts = {scene.scenes_id: scene.scenes_prose for scene in self.project.scenes}
        self._active_scene = ""
        if active:
            self.load_scene(active)

    def _save_current_draft(self) -> None:
        """Emit the current prose and retain it in the widget's draft cache."""
        if not self._active_scene:
            return
        content = self.editor.toPlainText()
        self._drafts[self._active_scene] = content
        self.save_state.setText("Saving…")
        self.scene_changed.emit(self._active_scene, content)

    def _update_word_count(self) -> None:
        words = len(re.findall(r"\b\w+[’'-]?\w*\b", self.editor.toPlainText()))
        self.word_count.setText(f"{words} word{'s' if words != 1 else ''}")
