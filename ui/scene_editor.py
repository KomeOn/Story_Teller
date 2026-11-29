"""Scene prose and structured dialogue editor for a StoryProject.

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
from html import escape

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QComboBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTextEdit,
    QTextBrowser,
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
    dialogues_changed = Signal(str, list)
    description_changed = Signal(str, str)
    scene_renamed = Signal(str, str)

    def __init__(self, project: StoryProject, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.project = project
        self._scenes_by_id = {scene.scenes_id: scene for scene in project.scenes}
        self._active_scene = ""
        self._drafts = {
            scene.scenes_id: scene.scenes_prose for scene in project.scenes
        }
        self._dialogue_drafts = {
            scene.scenes_id: [dict(item) for item in scene.scenes_dialogues]
            for scene in project.scenes
        }
        self._description_drafts = {
            scene.scenes_id: scene.scenes_description for scene in project.scenes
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
            QLabel#sceneDescriptionLabel { color: #687588; font-size: 10px; font-weight: 600; }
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
        description_label = QLabel("SCENE DESCRIPTION")
        description_label.setObjectName("sceneDescriptionLabel")
        description_label.setToolTip("Short outline summary for this scene")
        top_row.addWidget(description_label)
        self.breadcrumb = QLabel("Select a scene to begin")
        self.breadcrumb.setObjectName("breadcrumb")
        self.breadcrumb.setToolTip("Short summary shown in the story outline")
        top_row.addWidget(self.breadcrumb)
        top_row.addStretch()
        layout.addLayout(top_row)

        self.view_tabs = QTabWidget()
        self.view_tabs.setObjectName("scriptEditorTabs")
        layout.addWidget(self.view_tabs, stretch=1)

        read_view = QWidget()
        read_layout = QVBoxLayout(read_view)
        read_layout.setContentsMargins(0, 10, 0, 0)
        self.script_view = QTextBrowser()
        self.script_view.setOpenExternalLinks(False)
        self.script_view.setObjectName("scriptReader")
        read_layout.addWidget(self.script_view, stretch=1)
        self.view_tabs.addTab(read_view, "Read scene")

        edit_view = QWidget()
        edit_layout = QVBoxLayout(edit_view)
        edit_layout.setContentsMargins(0, 10, 0, 0)
        edit_layout.setSpacing(8)

        self.title = QLineEdit()
        self.title.setObjectName("sceneTitle")
        self.title.setPlaceholderText("Untitled scene")
        self.title.editingFinished.connect(self._commit_title)
        edit_layout.addWidget(self.title)

        description_label = QLabel("Scene description (outline summary)")
        edit_layout.addWidget(description_label)
        self.description_input = QLineEdit()
        self.description_input.setPlaceholderText("Short summary shown in the outline…")
        self.description_input.textChanged.connect(self._on_description_changed)
        edit_layout.addWidget(self.description_input)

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
        edit_layout.addLayout(toolbar)

        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setStyleSheet("color: #303846;")
        edit_layout.addWidget(line)

        dialogue_heading = QHBoxLayout()
        dialogue_heading.addWidget(QLabel("Script lines — in order"))
        dialogue_heading.addStretch()
        dialogue_hint = QLabel("Blank speaker = action direction")
        dialogue_hint.setToolTip(
            "Action directions are italicized lines between dialogue. Opening prose "
            "appears before all script lines."
        )
        dialogue_heading.addWidget(dialogue_hint)
        edit_layout.addLayout(dialogue_heading)
        self.dialogue_table = QTableWidget(0, 2)
        self.dialogue_table.setHorizontalHeaderLabels(
            ["Speaker (optional)", "Dialogue or action direction"]
        )
        self.dialogue_table.setColumnWidth(0, 150)
        self.dialogue_table.horizontalHeader().setStretchLastSection(True)
        self.dialogue_table.setMinimumHeight(110)
        self.dialogue_table.setMaximumHeight(210)
        self.dialogue_table.itemChanged.connect(self._on_dialogue_changed)
        dialogue_controls = QHBoxLayout()
        self.add_dialogue_button = QPushButton("Add script line")
        self.add_dialogue_button.clicked.connect(self._add_dialogue_row)
        self.remove_dialogue_button = QPushButton("Remove selected")
        self.remove_dialogue_button.clicked.connect(self._remove_dialogue_row)
        dialogue_controls.addWidget(self.add_dialogue_button)
        self.add_action_button = QPushButton("Add action direction")
        self.add_action_button.setToolTip(
            "Add an italicized action beat among the ordered script lines. "
            "Select a line to insert after it, or leave none selected to add it at the end."
        )
        self.add_action_button.clicked.connect(self._add_action_direction)
        dialogue_controls.addWidget(self.add_action_button)
        dialogue_controls.addWidget(self.remove_dialogue_button)
        dialogue_controls.addStretch()
        edit_layout.addWidget(self.dialogue_table)
        edit_layout.addLayout(dialogue_controls)

        prose_label = QLabel("Opening prose (before script lines)")
        prose_label.setToolTip(
            "Write the scene's opening narration or prose here. It always appears "
            "before the ordered dialogue and action directions."
        )
        edit_layout.addWidget(prose_label)
        self.editor = QTextEdit()
        self.editor.setPlaceholderText("Begin writing this scene…")
        self.editor.setAcceptRichText(False)
        self.editor.textChanged.connect(self._on_text_changed)
        edit_layout.addWidget(self.editor, stretch=1)

        footer = QHBoxLayout()
        self.word_count = QLabel("0 words")
        self.word_count.setObjectName("wordCount")
        footer.addWidget(self.word_count)
        footer.addStretch()
        self.save_state = QLabel("Saved locally")
        self.save_state.setObjectName("wordCount")
        footer.addWidget(self.save_state)
        edit_layout.addLayout(footer)
        self.view_tabs.addTab(edit_view, "Edit scene")
        self.view_tabs.currentChanged.connect(self._on_view_changed)
        self._refresh_script()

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
        self._show_dialogues(self._dialogue_drafts.get(scene_id, []))
        self.description_input.blockSignals(True)
        self.description_input.setText(self._description_drafts.get(scene_id, ""))
        self.description_input.blockSignals(False)
        self._update_word_count()
        self._refresh_script()
        self.save_state.setText("Saved")
        self.view_tabs.setCurrentIndex(0)

    def editor_focus(self) -> None:
        """Move keyboard focus to the prose editor."""
        self.editor.setFocus()

    def _on_text_changed(self) -> None:
        self._update_word_count()
        self.save_state.setText("Unsaved changes")
        if self._active_scene:
            self._drafts[self._active_scene] = self.editor.toPlainText()
            self._refresh_script()

    def _on_description_changed(self, description: str) -> None:
        """Update the active scene's short summary draft and preview."""
        if self._active_scene:
            self._description_drafts[self._active_scene] = description
            self.breadcrumb.setText(description or "No scene description")
            self.save_state.setText("Unsaved changes")
            self._refresh_script()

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
        """Ask the application layer to persist the current scene draft."""
        self._save_current_draft()

    def _show_dialogues(self, dialogues: list[dict[str, str]]) -> None:
        """Render structured speaker and dialogue pairs for the active scene."""
        self.dialogue_table.blockSignals(True)
        self.dialogue_table.setRowCount(0)
        for dialogue in dialogues:
            self._insert_dialogue_row(dialogue.get("speaker", ""), dialogue.get("text", ""))
        self.dialogue_table.blockSignals(False)

    def _insert_dialogue_row(
        self, speaker: str = "", text: str = "", row: int | None = None
    ) -> None:
        insert_at = self.dialogue_table.rowCount() if row is None else max(
            0, min(row, self.dialogue_table.rowCount())
        )
        self.dialogue_table.insertRow(insert_at)
        character_names = [character.attributes.name for character in self.project.characters]
        speaker_box = QComboBox()
        speaker_box.setEditable(True)
        speaker_box.addItems(character_names)
        speaker_box.setCurrentText(speaker)
        speaker_box.currentTextChanged.connect(self._on_dialogue_changed)
        self.dialogue_table.setCellWidget(insert_at, 0, speaker_box)
        self.dialogue_table.setItem(insert_at, 1, QTableWidgetItem(text))

    def _add_dialogue_row(self) -> None:
        """Add an empty dialogue line with known characters as speaker choices."""
        self._insert_dialogue_row()
        self._on_dialogue_changed()

    def _add_action_direction(self) -> None:
        """Add an empty-speaker action row after the selected line or at the end."""
        selected_row = self.dialogue_table.currentRow()
        row = selected_row + 1 if selected_row >= 0 else self.dialogue_table.rowCount()
        self._insert_dialogue_row(row=row)
        self.dialogue_table.setCurrentCell(row, 1)
        item = self.dialogue_table.item(row, 1)
        if item is not None:
            self.dialogue_table.editItem(item)
        self._on_dialogue_changed()

    def _remove_dialogue_row(self) -> None:
        """Remove the selected structured dialogue line."""
        row = self.dialogue_table.currentRow()
        if row >= 0:
            self.dialogue_table.removeRow(row)
            self._on_dialogue_changed()

    def _on_dialogue_changed(self, *_args) -> None:
        """Mark the dialogue draft as changed while retaining the prose state."""
        if self._active_scene:
            self.save_state.setText("Unsaved changes")
            self._dialogue_drafts[self._active_scene] = self._current_dialogues()
            self._refresh_script()

    def _on_view_changed(self, index: int) -> None:
        """Save the active scene when switching from editing to script reading."""
        if index == 0:
            self._save_current_draft()

    def _current_dialogues(self) -> list[dict[str, str]]:
        """Read nonempty dialogue rows in their displayed order."""
        dialogues = []
        for row in range(self.dialogue_table.rowCount()):
            speaker_box = self.dialogue_table.cellWidget(row, 0)
            text_item = self.dialogue_table.item(row, 1)
            speaker = speaker_box.currentText().strip() if speaker_box else ""
            text = text_item.text() if text_item else ""
            if speaker or text:
                dialogues.append({"speaker": speaker, "text": text})
        return dialogues

    def _refresh_script(self, *_args) -> None:
        """Render only the active scene as a read-only screenplay-style page."""
        if not hasattr(self, "script_view"):
            return
        scene = self._scenes_by_id.get(self._active_scene)
        if scene is None:
            self.script_view.setHtml("<p>Select a scene to read it.</p>")
            return
        content = self._scene_script_html(
            scene,
            self._description_drafts.get(scene.scenes_id, scene.scenes_description),
            self._drafts.get(scene.scenes_id, scene.scenes_prose),
            self._dialogue_drafts.get(scene.scenes_id, scene.scenes_dialogues),
        )
        self.script_view.setHtml(
            "<html><head><style>body{background:#1c212a;color:#e8edf5;"
            "font-family:Georgia,serif;line-height:1.7;margin:32px 12%;}"
            "h1{font-family:Segoe UI,sans-serif;color:#f5f8fc;font-size:26px;"
            "border-bottom:1px solid #343d4b;padding-bottom:12px;margin-bottom:24px;}"
            ".description{font-style:italic;color:#9aa6b5;margin:0 0 24px;}"
            ".prose{margin:0 3% 18px;white-space:pre-wrap;}"
            ".stage{font-style:italic;color:#c4cedb;margin:18px 8%;white-space:pre-wrap;}"
            ".speaker{font-family:Segoe UI,sans-serif;font-weight:bold;color:#b9c3d0;"
            "text-transform:uppercase;margin:22px 0 2px 28%;}"
            ".line{margin:0 18% 8px 18%;white-space:pre-wrap;}"
            "</style></head><body>" + content + "</body></html>"
        )

    @staticmethod
    def _scene_script_html(
        scene, description: str, prose: str, dialogues: list[dict[str, str]]
    ) -> str:
        """Format one scene's action and ordered speaker lines for reading."""
        parts = [f"<h1>{escape(scene.scenes_name)}</h1>"]
        if description:
            parts.append(f'<p class="description">{escape(description)}</p>')
        if prose:
            parts.append(f'<p class="prose">{escape(prose)}</p>')
        for dialogue in dialogues:
            speaker = escape(dialogue.get("speaker", "").strip())
            text = escape(dialogue.get("text", "")).replace("\n", "<br>")
            if speaker:
                parts.append(f'<p class="speaker">{speaker}</p>')
                parts.append(f'<p class="line">{text}</p>')
            else:
                parts.append(f'<p class="stage">{text}</p>')
        return "".join(parts)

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
        self._dialogue_drafts = {
            scene.scenes_id: [dict(item) for item in scene.scenes_dialogues]
            for scene in self.project.scenes
        }
        self._description_drafts = {
            scene.scenes_id: scene.scenes_description for scene in self.project.scenes
        }
        self._refresh_script()
        self._active_scene = ""
        if active:
            self.load_scene(active)

    def _save_current_draft(self) -> None:
        """Emit the current prose and retain it in the widget's draft cache."""
        if not self._active_scene:
            return
        content = self.editor.toPlainText()
        self._drafts[self._active_scene] = content
        dialogues = self._current_dialogues()
        self._dialogue_drafts[self._active_scene] = dialogues
        self.save_state.setText("Saving…")
        self.scene_changed.emit(self._active_scene, content)
        self.dialogues_changed.emit(self._active_scene, dialogues)
        self.description_changed.emit(
            self._active_scene,
            self._description_drafts.get(self._active_scene, ""),
        )
        self._refresh_script()

    def _update_word_count(self) -> None:
        words = len(re.findall(r"\b\w+[’'-]?\w*\b", self.editor.toPlainText()))
        self.word_count.setText(f"{words} word{'s' if words != 1 else ''}")
