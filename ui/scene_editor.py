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

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QAction, QFont, QTextCharFormat, QTextCursor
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
        self.title.editingFinished.connect(self._save_current_draft)
        layout.addWidget(self.title)

        toolbar = QHBoxLayout()
        toolbar.setSpacing(2)
        self._add_format_button(toolbar, "B", "Bold", self._toggle_bold)
        self._add_format_button(toolbar, "I", "Italic", self._toggle_italic)
        self._add_format_button(toolbar, "H1", "Heading", self._toggle_heading)
        toolbar.addStretch()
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

    def _add_format_button(self, layout: QHBoxLayout, label: str, tooltip: str, handler) -> None:
        button = QToolButton()
        button.setText(label)
        button.setToolTip(tooltip)
        button.setCheckable(label in {"B", "I"})
        button.clicked.connect(handler)
        layout.addWidget(button)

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
        self.save_state.setText("Saved locally")

    def editor_focus(self) -> None:
        """Move keyboard focus to the prose editor."""
        self.editor.setFocus()

    def _on_text_changed(self) -> None:
        self._update_word_count()
        self.save_state.setText("Unsaved changes")

    def _save_current_draft(self) -> None:
        if not self._active_scene:
            return
        content = self.editor.toPlainText()
        self._drafts[self._active_scene] = content
        self.scene_changed.emit(self._active_scene, content)
        self.save_state.setText("Saved locally")

    def _update_word_count(self) -> None:
        words = len(re.findall(r"\b\w+[’'-]?\w*\b", self.editor.toPlainText()))
        self.word_count.setText(f"{words} word{'s' if words != 1 else ''}")

    def _toggle_bold(self) -> None:
        fmt = QTextCharFormat()
        is_bold = self.editor.fontWeight() >= QFont.Weight.Bold
        fmt.setFontWeight(QFont.Weight.Normal if is_bold else QFont.Weight.Bold)
        self.editor.mergeCurrentCharFormat(fmt)

    def _toggle_italic(self) -> None:
        fmt = QTextCharFormat()
        fmt.setFontItalic(not self.editor.fontItalic())
        self.editor.mergeCurrentCharFormat(fmt)

    def _toggle_heading(self) -> None:
        cursor = self.editor.textCursor()
        cursor.select(QTextCursor.SelectionType.LineUnderCursor)
        fmt = QTextCharFormat()
        fmt.setFontPointSize(20 if cursor.charFormat().fontPointSize() < 20 else 16)
        fmt.setFontWeight(QFont.Weight.Bold)
        cursor.mergeCharFormat(fmt)

