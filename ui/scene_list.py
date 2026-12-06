"""Project-backed outline for navigating story arcs and scenes.

Main arc rows precede diversion rows, and each scene group follows the arc's
``scene_ids_in_order``. Scene selection signals carry stable scene IDs, so
duplicate titles do not make navigation ambiguous.

Example::

    from PySide6.QtWidgets import QApplication

    from samples.sample_project import create_sample_project
    from ui.scene_list import SceneListPane

    app = QApplication([])
    project = create_sample_project()
    outline = SceneListPane(project)
    outline.scene_selected.connect(print)  # Receives a scene ID.
    outline.select_scene("scene-2")
    outline.show()
    app.exec()
"""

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
from domain.models import ArcType, StoryProject


class SceneListPane(QWidget):
    """Searchable arc and scene navigator backed by a :class:`StoryProject`.

    Assigned scenes are shown under their arcs in stored order. Unassigned
    scenes get a separate group. ``scene_selected`` emits a stable scene ID;
    requests from other panes can use :meth:`select_scene` to reveal filtered
    or collapsed rows.
    """

    scene_selected = Signal(str)
    add_scene_requested = Signal()
    create_diversion_requested = Signal(str)
    rename_arc_requested = Signal(str)
    assign_scene_requested = Signal(str)
    create_arc_from_unassigned_requested = Signal(str)
    move_scene_to_arc_requested = Signal(str, str)
    set_return_requested = Signal(str, str)
    clear_return_requested = Signal(str)
    reorder_scene_requested = Signal(str, str, int)

    def __init__(self, project: StoryProject, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.project = project
        self._scenes_by_id = {scene.scenes_id: scene for scene in project.scenes}
        self._expanded_before_search: list[tuple[QTreeWidgetItem, bool]] | None = None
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
        self.project_title = QLabel(self.project.project_name)
        self.project_title.setObjectName("projectTitle")
        title_box.addWidget(self.project_title)
        self.project_meta = QLabel()
        self.project_meta.setObjectName("projectMeta")
        title_box.addWidget(self.project_meta)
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
        """Build arc groups and ordered scene rows from the supplied project."""
        self.tree.clear()
        self._scenes_by_id = {scene.scenes_id: scene for scene in self.project.scenes}
        self.project_title.setText(self.project.project_name)
        self.project_meta.setText(f"{len(self.project.scenes)} scenes  ·  {len(self.project.arcs)} arcs")
        selected = None
        ordered_arcs = [
            arc for arc in self.project.arcs if arc.arc_type is ArcType.MAIN
        ] + [
            arc for arc in self.project.arcs if arc.arc_type is ArcType.DIVERSION
        ]
        for arc in ordered_arcs:
            is_diversion = arc.arc_type.name == "DIVERSION"
            group = self._add_group(
                self.tree,
                arc.arcs_name,
                accent="#bd85ff" if is_diversion else None,
            )
            group.setData(0, Qt.ItemDataRole.UserRole + 1, arc.arcs_id)
            # A scene belongs once in each arc group, even if stored order
            # data contains repeated IDs. Preserve its first position.
            for scene_id in dict.fromkeys(arc.scene_ids_in_order):
                scene = self._scenes_by_id.get(scene_id)
                if scene is None:
                    missing = QTreeWidgetItem(group, [f"Missing scene: {scene_id}"])
                    missing.setData(0, Qt.ItemDataRole.UserRole, "missing")
                    missing.setFlags(missing.flags() & ~Qt.ItemFlag.ItemIsSelectable)
                    missing.setForeground(0, QColor("#e0a56b"))
                    continue
                item = self._add_scene(group, scene.scenes_id, scene.scenes_name, scene.scenes_description)
                if selected is None:
                    selected = item

        # Keep project scenes visible even if they have not been placed in an arc.
        assigned_ids = {
            scene_id
            for arc in self.project.arcs
            for scene_id in arc.scene_ids_in_order
            if scene_id in self._scenes_by_id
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
        elif not self.project.scenes:
            empty = QTreeWidgetItem(self.tree, ["No scenes yet"])
            empty.setData(0, Qt.ItemDataRole.UserRole, "empty")
            empty.setFlags(empty.flags() & ~Qt.ItemFlag.ItemIsSelectable)
            empty.setForeground(0, QColor("#8e98a7"))

    def refresh_project(self, selected_scene_id: str | None = None) -> None:
        """Rebuild the outline after a project edit and restore selection."""
        self._populate_project()
        if selected_scene_id:
            self.select_scene(selected_scene_id)

    def update_scene_description(self, scene_id: str, description: str) -> None:
        """Update a scene's summary tooltip without disturbing outline selection."""
        pending = [self.tree.topLevelItem(i) for i in range(self.tree.topLevelItemCount())]
        while pending:
            item = pending.pop()
            if item.data(0, Qt.ItemDataRole.UserRole) == scene_id:
                item.setData(0, Qt.ItemDataRole.UserRole + 1, description)
                item.setToolTip(0, description)
            pending.extend(item.child(i) for i in range(item.childCount()))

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
        item.setData(0, Qt.ItemDataRole.UserRole + 1, summary)
        item.setToolTip(0, summary)
        return item

    def _bold_font(self):
        font = self.font()
        font.setBold(True)
        font.setPointSize(9)
        return font

    def _filter_items(self, query: str) -> None:
        """Filter rows by scene title or description while retaining expansion state."""
        query = query.strip().casefold()
        if query and self._expanded_before_search is None:
            self._expanded_before_search = self._capture_expansion_state()
        for index in range(self.tree.topLevelItemCount()):
            self._filter_branch(self.tree.topLevelItem(index), query)
        if not query and self._expanded_before_search is not None:
            for item, was_expanded in self._expanded_before_search:
                item.setExpanded(was_expanded)
            self._expanded_before_search = None

    def _capture_expansion_state(self) -> list[tuple[QTreeWidgetItem, bool]]:
        state = []
        pending = [self.tree.topLevelItem(i) for i in range(self.tree.topLevelItemCount())]
        while pending:
            item = pending.pop()
            if item.childCount():
                state.append((item, item.isExpanded()))
            pending.extend(item.child(i) for i in range(item.childCount()))
        return state

    def _filter_branch(self, item: QTreeWidgetItem, query: str) -> bool:
        scene_id = item.data(0, Qt.ItemDataRole.UserRole)
        is_scene = scene_id in self._scenes_by_id
        summary = item.data(0, Qt.ItemDataRole.UserRole + 1) or ""
        own_match = is_scene and (
            query in item.text(0).casefold() or query in summary.casefold()
        )
        child_match = False
        for index in range(item.childCount()):
            child_match = self._filter_branch(item.child(index), query) or child_match
        visible = (own_match if is_scene else child_match) or not query
        item.setHidden(not visible)
        if query and child_match:
            item.setExpanded(True)
        return own_match or child_match

    def _emit_selected_scene(self) -> None:
        """Emit the stable ID of the selected scene row, if one is selected."""
        item = self.tree.currentItem()
        if item and item.data(0, Qt.ItemDataRole.UserRole) in self._scenes_by_id:
            self.scene_selected.emit(item.data(0, Qt.ItemDataRole.UserRole))

    def select_scene(self, scene_id: str) -> None:
        """Reveal and select a scene requested by another pane, such as the graph."""
        if self.search.text():
            self.search.clear()

        pending = [self.tree.topLevelItem(i) for i in range(self.tree.topLevelItemCount())]
        while pending:
            item = pending.pop()
            if item.data(0, Qt.ItemDataRole.UserRole) == scene_id:
                ancestors = []
                parent = item.parent()
                while parent is not None:
                    ancestors.append(parent)
                    parent = parent.parent()
                for ancestor in reversed(ancestors):
                    ancestor.setExpanded(True)
                self.tree.setCurrentItem(item)
                self.tree.scrollToItem(item, QAbstractItemView.ScrollHint.PositionAtCenter)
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
        """Show scene or diversion actions for the row under the pointer."""
        item = self.tree.itemAt(position)
        if not item:
            return
        item_type = item.data(0, Qt.ItemDataRole.UserRole)
        if item_type == "group":
            arc_id = item.data(0, Qt.ItemDataRole.UserRole + 1)
            arc = next((arc for arc in self.project.arcs if arc.arcs_id == arc_id), None)
            if arc is None:
                return
            menu = QMenu(self)
            rename = menu.addAction("Rename arc…")
            rename.triggered.connect(lambda: self.rename_arc_requested.emit(arc_id))
            if arc.arc_type is ArcType.MAIN:
                menu.exec(self.tree.viewport().mapToGlobal(position))
                return
            menu.addSeparator()
            action = menu.addAction("Set diversion return point…")
            action.triggered.connect(lambda: self.set_return_requested.emit(arc_id, ""))
            link = next((link for link in self.project.diversion_links if link.destination_arc_id == arc_id), None)
            if link is not None and link.return_scene_id is not None:
                action = menu.addAction("Clear diversion return point")
                action.triggered.connect(lambda: self.clear_return_requested.emit(arc_id))
            menu.exec(self.tree.viewport().mapToGlobal(position))
            return
        if item_type not in self._scenes_by_id:
            return
        self.tree.setCurrentItem(item)
        scene_id = item.data(0, Qt.ItemDataRole.UserRole)
        group = item.parent()
        arc_id = group.data(0, Qt.ItemDataRole.UserRole + 1) if group else None
        arc = next((arc for arc in self.project.arcs if arc.arcs_id == arc_id), None)
        menu = QMenu(self)
        if arc is None:
            assign = menu.addAction("Assign to arc…")
            assign.triggered.connect(lambda: self.assign_scene_requested.emit(scene_id))
            create_arc = menu.addAction("Create new arc with this scene…")
            create_arc.triggered.connect(
                lambda: self.create_arc_from_unassigned_requested.emit(scene_id)
            )
            menu.exec(self.tree.viewport().mapToGlobal(position))
            return
        if arc is not None:
            move = menu.addAction("Move to another arc…")
            move.triggered.connect(
                lambda: self.move_scene_to_arc_requested.emit(arc_id, scene_id)
            )
            menu.addSeparator()
            if arc.arc_type is ArcType.MAIN:
                action = menu.addAction("Create diversion from this scene")
                action.triggered.connect(lambda: self.create_diversion_requested.emit(scene_id))
            else:
                action = menu.addAction("Set diversion return point…")
                action.triggered.connect(lambda: self.set_return_requested.emit(arc_id, scene_id))
                link = next((link for link in self.project.diversion_links if link.destination_arc_id == arc_id), None)
                if link is not None and link.return_scene_id is not None:
                    action = menu.addAction("Clear diversion return point")
                    action.triggered.connect(lambda: self.clear_return_requested.emit(arc_id))
            menu.addSeparator()
            position_in_arc = arc.scene_ids_in_order.index(scene_id) if scene_id in arc.scene_ids_in_order else -1
            earlier = menu.addAction("Move earlier")
            earlier.setEnabled(position_in_arc > 0)
            earlier.triggered.connect(lambda: self.reorder_scene_requested.emit(arc_id, scene_id, position_in_arc - 1))
            later = menu.addAction("Move later")
            later.setEnabled(0 <= position_in_arc < len(arc.scene_ids_in_order) - 1)
            later.triggered.connect(lambda: self.reorder_scene_requested.emit(arc_id, scene_id, position_in_arc + 1))
        menu.exec(self.tree.viewport().mapToGlobal(position))
