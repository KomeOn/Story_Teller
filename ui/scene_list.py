"""The left-hand story outline used to navigate scenes."""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QAction, QColor, QIcon
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMenu,
    QPushButton,
    QToolButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)


@dataclass(frozen=True)
class Scene:
    """Temporary UI data until the project repository is introduced."""

    title: str
    summary: str
    status: str = "planned"


class SceneListPane(QWidget):
    """A searchable, hierarchical navigator for acts, chapters, and scenes."""

    scene_selected = Signal(str)
    add_scene_requested = Signal()

    STATUS_COLOURS = {
        "planned": "#8e98a7",
        "draft": "#4f9cf9",
        "revised": "#36b37e",
    }

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._build_ui()
        self._populate_sample_story()

    def _build_ui(self) -> None:
        self.setObjectName("sceneListPane")
        self.setMinimumWidth(270)
        self.setStyleSheet(
            """
            QWidget#sceneListPane { background: #171b22; color: #e8edf5; }
            QLabel#projectTitle { font-size: 18px; font-weight: 700; }
            QLabel#projectMeta { color: #8e98a7; font-size: 11px; }
            QLineEdit {
                background: #222832; border: 1px solid #343d4b; border-radius: 7px;
                padding: 8px 10px; color: #e8edf5;
            }
            QLineEdit:focus { border: 1px solid #4f9cf9; }
            QTreeWidget {
                background: transparent; border: none; outline: 0; padding-top: 4px;
            }
            QTreeWidget::item { height: 30px; border-radius: 5px; padding: 1px 4px; }
            QTreeWidget::item:hover { background: #252c37; }
            QTreeWidget::item:selected { background: #273e5b; color: #ffffff; }
            QTreeWidget::branch { background: transparent; }
            QPushButton#newSceneButton {
                background: #397fd4; border: none; border-radius: 7px; color: white;
                font-weight: 600; padding: 9px;
            }
            QPushButton#newSceneButton:hover { background: #4f9cf9; }
            QToolButton { color: #b9c3d0; border: none; padding: 5px; border-radius: 5px; }
            QToolButton:hover { background: #252c37; color: white; }
            QMenu { background: #222832; color: #e8edf5; border: 1px solid #343d4b; }
            QMenu::item { padding: 7px 22px; }
            QMenu::item:selected { background: #273e5b; }
            """
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 16, 14, 14)
        layout.setSpacing(10)

        header = QHBoxLayout()
        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        title = QLabel("The Ashen City")
        title.setObjectName("projectTitle")
        title_box.addWidget(title)
        meta = QLabel("8 scenes  ·  2 chapters")
        meta.setObjectName("projectMeta")
        title_box.addWidget(meta)
        header.addLayout(title_box)
        header.addStretch()

        self.options_button = QToolButton()
        self.options_button.setText("•••")
        self.options_button.setToolTip("Outline options")
        self.options_button.clicked.connect(self._show_options_menu)
        header.addWidget(self.options_button, alignment=Qt.AlignmentFlag.AlignTop)
        layout.addLayout(header)

        self.search = QLineEdit()
        self.search.setPlaceholderText("Search scenes")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._filter_items)
        layout.addWidget(self.search)

        outline_label = QLabel("STORY OUTLINE")
        outline_label.setStyleSheet("color: #8e98a7; font-size: 10px; font-weight: 700;")
        layout.addWidget(outline_label)

        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setIndentation(17)
        self.tree.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self._show_item_menu)
        self.tree.itemSelectionChanged.connect(self._emit_selected_scene)
        self.tree.header().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.tree, stretch=1)

        separator = QFrame()
        separator.setFrameShape(QFrame.Shape.HLine)
        separator.setStyleSheet("color: #303846;")
        layout.addWidget(separator)

        self.new_scene_button = QPushButton("+  New scene")
        self.new_scene_button.setObjectName("newSceneButton")
        self.new_scene_button.clicked.connect(self.add_scene_requested.emit)
        layout.addWidget(self.new_scene_button)

    def _populate_sample_story(self) -> None:
        opening = self._add_group(self.tree, "ACT I  ·  THE FALL")
        chapter_one = self._add_group(opening, "Chapter 1  ·  Smoke over Aster")
        self._add_scene(chapter_one, Scene("The city is attacked", "Draft · 842 words", "draft"))
        self._add_scene(chapter_one, Scene("The northern gate", "Planned", "planned"))

        chapter_two = self._add_group(opening, "Chapter 2  ·  The escape")
        selected = self._add_scene(chapter_two, Scene("Mira stays behind", "Draft · 1,126 words", "draft"))
        self._add_scene(chapter_two, Scene("Across the river", "Planned", "planned"))

        diversion = self._add_group(self.tree, "MIRA'S DIVERSION  ·  ACTIVE", accent="#bd85ff")
        self._add_scene(diversion, Scene("Under the old city", "Draft · 956 words", "draft"))
        self._add_scene(diversion, Scene("The enemy's map", "Revised · 1,284 words", "revised"))

        return_act = self._add_group(self.tree, "ACT II  ·  RETURN")
        chapter_eight = self._add_group(return_act, "Chapter 8  ·  A message in ash")
        self._add_scene(chapter_eight, Scene("Mira returns", "Planned", "planned"))

        self.tree.expandAll()
        self.tree.setCurrentItem(selected)

    def _add_group(
        self, parent: QTreeWidget | QTreeWidgetItem, title: str, accent: str | None = None
    ) -> QTreeWidgetItem:
        item = QTreeWidgetItem(parent, [title])
        item.setData(0, Qt.ItemDataRole.UserRole, "group")
        item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsSelectable)
        colour = accent or "#aeb8c6"
        item.setForeground(0, QColor(colour))
        item.setFont(0, self._bold_font())
        return item

    def _add_scene(self, parent: QTreeWidgetItem, scene: Scene) -> QTreeWidgetItem:
        item = QTreeWidgetItem(parent, [scene.title])
        item.setData(0, Qt.ItemDataRole.UserRole, "scene")
        item.setData(0, Qt.ItemDataRole.UserRole + 1, scene.summary)
        item.setData(0, Qt.ItemDataRole.UserRole + 2, scene.status)
        item.setToolTip(0, scene.summary)
        item.setIcon(0, self._status_icon(scene.status))
        return item

    def _bold_font(self):
        font = self.font()
        font.setBold(True)
        font.setPointSize(9)
        return font

    def _status_icon(self, status: str) -> QIcon:
        # A text glyph keeps this prototype asset-free; richer icons can replace it later.
        from PySide6.QtGui import QPainter, QPixmap

        pixmap = QPixmap(10, 10)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setBrush(QColor(self.STATUS_COLOURS[status]))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(1, 1, 8, 8)
        painter.end()
        return QIcon(pixmap)

    def _filter_items(self, query: str) -> None:
        query = query.strip().casefold()
        for index in range(self.tree.topLevelItemCount()):
            self._filter_branch(self.tree.topLevelItem(index), query)

    def _filter_branch(self, item: QTreeWidgetItem, query: str) -> bool:
        own_match = query in item.text(0).casefold()
        child_match = False
        for index in range(item.childCount()):
            child_match = self._filter_branch(item.child(index), query) or child_match
        visible = own_match or child_match or not query
        item.setHidden(not visible)
        if query and child_match:
            item.setExpanded(True)
        return own_match or child_match

    def _emit_selected_scene(self) -> None:
        item = self.tree.currentItem()
        if item and item.data(0, Qt.ItemDataRole.UserRole) == "scene":
            self.scene_selected.emit(item.text(0))

    def select_scene(self, title: str) -> None:
        """Select a scene requested by another pane, such as the graph canvas."""
        matches = self.tree.findItems(title, Qt.MatchFlag.MatchExactly | Qt.MatchFlag.MatchRecursive)
        if matches:
            self.tree.setCurrentItem(matches[0])

    def _show_options_menu(self) -> None:
        menu = QMenu(self)
        expand = QAction("Expand all", self, triggered=self.tree.expandAll)
        collapse = QAction("Collapse all", self, triggered=self.tree.collapseAll)
        menu.addAction(expand)
        menu.addAction(collapse)
        menu.exec(self.options_button.mapToGlobal(self.options_button.rect().bottomLeft()))

    def _show_item_menu(self, position) -> None:
        item = self.tree.itemAt(position)
        if not item or item.data(0, Qt.ItemDataRole.UserRole) != "scene":
            return
        menu = QMenu(self)
        menu.addAction("Rename scene")
        menu.addAction("Duplicate scene")
        menu.addSeparator()
        menu.addAction("Move to diversion")
        menu.exec(self.tree.viewport().mapToGlobal(position))
