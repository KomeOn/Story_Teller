"""The left-hand story outline used to navigate scenes."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QAction, QColor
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
from domain.models import StoryProject


class SceneListPane(QWidget):
    """A searchable, hierarchical navigator for acts, chapters, and scenes."""

    scene_selected = Signal(str)
    add_scene_requested = Signal()

    def __init__(self, project: StoryProject, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.project = project
        self._scenes_by_id = {scene.scenes_id: scene for scene in project.scenes}
        self._build_ui()
        self._populate_project()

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
        title = QLabel(self.project.project_name)
        title.setObjectName("projectTitle")
        title_box.addWidget(title)
        meta = QLabel(f"{len(self.project.scenes)} scenes  ·  {len(self.project.arcs)} arcs")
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

    def _populate_project(self) -> None:
        selected = None
        for arc in self.project.arcs:
            is_diversion = arc.arc_type.name == "DIVERSION"
            group = self._add_group(
                self.tree,
                arc.arcs_name,
                accent="#bd85ff" if is_diversion else None,
            )
            for scene_id in arc.scene_ids_in_order:
                scene = self._scenes_by_id[scene_id]
                item = self._add_scene(group, scene.scenes_id, scene.scenes_name, scene.scenes_description)
                if selected is None:
                    selected = item

        # Keep project scenes visible even if they have not been placed in an arc.
        assigned_ids = {
            scene_id for arc in self.project.arcs for scene_id in arc.scene_ids_in_order
        }
        unassigned = [scene for scene in self.project.scenes if scene.scenes_id not in assigned_ids]
        if unassigned:
            group = self._add_group(self.tree, "Unassigned scenes")
            for scene in unassigned:
                item = self._add_scene(group, scene.scenes_id, scene.scenes_name, scene.scenes_description)
                if selected is None:
                    selected = item

        self.tree.expandAll()
        if selected is not None:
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

    def _add_scene(
        self, parent: QTreeWidgetItem, scene_id: str, title: str, summary: str
    ) -> QTreeWidgetItem:
        item = QTreeWidgetItem(parent, [title])
        item.setData(0, Qt.ItemDataRole.UserRole, scene_id)
        item.setToolTip(0, summary)
        return item

    def _bold_font(self):
        font = self.font()
        font.setBold(True)
        font.setPointSize(9)
        return font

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
        if item and item.data(0, Qt.ItemDataRole.UserRole) in self._scenes_by_id:
            self.scene_selected.emit(item.data(0, Qt.ItemDataRole.UserRole))

    def select_scene(self, scene_id: str) -> None:
        """Select a scene requested by another pane, such as the graph canvas."""
        pending = [self.tree.topLevelItem(i) for i in range(self.tree.topLevelItemCount())]
        while pending:
            item = pending.pop()
            if item.data(0, Qt.ItemDataRole.UserRole) == scene_id:
                self.tree.setCurrentItem(item)
                return
            pending.extend(item.child(i) for i in range(item.childCount()))

    def _show_options_menu(self) -> None:
        menu = QMenu(self)
        expand = QAction("Expand all", self, triggered=self.tree.expandAll)
        collapse = QAction("Collapse all", self, triggered=self.tree.collapseAll)
        menu.addAction(expand)
        menu.addAction(collapse)
        menu.exec(self.options_button.mapToGlobal(self.options_button.rect().bottomLeft()))

    def _show_item_menu(self, position) -> None:
        item = self.tree.itemAt(position)
        if not item or item.data(0, Qt.ItemDataRole.UserRole) not in self._scenes_by_id:
            return
        menu = QMenu(self)
        menu.addAction("Rename scene")
        menu.addAction("Duplicate scene")
        menu.addSeparator()
        menu.addAction("Move to diversion")
        menu.exec(self.tree.viewport().mapToGlobal(position))
