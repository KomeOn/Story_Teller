"""The centre pane for drafting an individual story scene."""

from __future__ import annotations

import re

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QAction, QFont, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QTextEdit,
    QToolButton,
    QVBoxLayout,
    QWidget,
)


class SceneEditorPane(QWidget):
    """Drafting controls and prose content for the selected scene.

    Content is intentionally held in memory for this UI slice. Persistence will
    move it into the story repository without changing the pane's interface.
    """

    scene_changed = Signal(str, str)

    SAMPLE_CONTENT = {
        "Mira stays behind": (
            "The bells began before the smoke reached the eastern wall.\n\n"
            "Mira watched the last of the river boats pull away, then stepped back "
            "from the quay. Someone had to remain inside the city long enough to find "
            "out why the gates had opened.\n\n"
            "\"Go,\" she said. \"I will find you.\""
        ),
        "Under the old city": (
            "The tunnels remembered every flood the city had survived. Mira followed "
            "the old watermarks downward, keeping one hand against the cold stone."
        ),
        "The enemy's map": (
            "The map was not a map of streets. It was a map of absences: gates left "
            "unguarded, wells poisoned, and a road through the marsh no one had used in years."
        ),
    }

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._active_scene = ""
        self._drafts: dict[str, str] = dict(self.SAMPLE_CONTENT)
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
        self.status = QComboBox()
        self.status.addItems(["Planned", "Draft", "Revised"])
        self.status.setToolTip("Scene status")
        top_row.addWidget(self.status)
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

    def load_scene(self, title: str) -> None:
        """Show the requested scene while retaining unsaved UI-only drafts."""
        self._save_current_draft()
        self._active_scene = title
        self.breadcrumb.setText(self._breadcrumb_for(title))
        self.title.setText(title)
        self.status.setCurrentText(self._status_for(title))
        self.editor.blockSignals(True)
        self.editor.setPlainText(self._drafts.get(title, ""))
        self.editor.blockSignals(False)
        self._update_word_count()
        self.save_state.setText("Saved locally")

    def editor_focus(self) -> None:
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

    @staticmethod
    def _breadcrumb_for(title: str) -> str:
        if title in {"Under the old city", "The enemy's map"}:
            return "Mira's diversion  /  Parallel arc"
        if title == "Mira returns":
            return "Act II  /  Chapter 8"
        return "Act I  /  Chapter 2"

    @staticmethod
    def _status_for(title: str) -> str:
        if title == "The enemy's map":
            return "Revised"
        if title in {"The northern gate", "Across the river", "Mira returns"}:
            return "Planned"
        return "Draft"
