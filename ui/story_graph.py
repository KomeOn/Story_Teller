"""Interactive graph view of a project's arcs, scenes, and relationships.

Arc order and typed relationships are read from ``StoryProject``; rendering
does not rewrite the project model. Graph selection emits a stable scene ID,
which lets an outline or editor pane open the same scene.

Example::

    from PySide6.QtWidgets import QApplication

    from samples.sample_project import create_sample_project
    from ui.story_graph import StoryGraphPane

    app = QApplication([])
    project = create_sample_project()
    graph = StoryGraphPane(project)
    graph.scene_selected.connect(print)  # Receives the clicked scene ID.
    graph.fit_graph()
    graph.show()
    app.exec()
"""

from __future__ import annotations

import json
from math import atan2, cos, sin
from urllib.parse import quote

from PySide6.QtCore import QPointF, QRectF, Qt, QSettings, Signal
from PySide6.QtGui import QAction, QColor, QFont, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import (
    QGraphicsItem,
    QGraphicsObject,
    QGraphicsPathItem,
    QGraphicsPolygonItem,
    QGraphicsScene,
    QGraphicsView,
    QColorDialog,
    QHBoxLayout,
    QLabel,
    QMenu,
    QToolButton,
    QVBoxLayout,
    QWidget,
)
from domain.models import ArcType, EdgeType, StoryProject


class StoryNode(QGraphicsObject):
    """Selectable visual occurrence of a scene in one arc lane.

    ``scene_id`` identifies the underlying scene; ``arc_id`` identifies this
    occurrence's lane. The same scene ID may therefore appear in more than one
    lane while still emitting the same selection signal.
    """

    selected_in_graph = Signal(str)

    WIDTH = 210
    HEIGHT = 106

    def __init__(
        self,
        scene_id: str,
        arc_id: str,
        title: str,
        subtitle: str,
        colour: str = "#397fd4",
    ) -> None:
        super().__init__()
        self.scene_id = scene_id
        self.arc_id = arc_id
        self.title = title
        self.subtitle = subtitle
        self.colour = QColor(colour)
        self.setFlag(QGraphicsObject.GraphicsItemFlag.ItemIsSelectable)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(f"{title}\n\n{subtitle}" if subtitle else title)

    def boundingRect(self) -> QRectF:
        return QRectF(0, 0, self.WIDTH, self.HEIGHT)

    def paint(self, painter: QPainter, option, widget=None) -> None:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.boundingRect()
        is_selected = self.isSelected()

        painter.setPen(QPen(QColor("#87bfff") if is_selected else QColor("#3a4658"), 2 if is_selected else 1))
        painter.setBrush(QColor("#263344") if is_selected else QColor("#222a35"))
        painter.drawRoundedRect(rect, 9, 9)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(self.colour)
        painter.drawRoundedRect(QRectF(0, 0, 5, self.HEIGHT), 3, 3)

        title_font = QFont()
        title_font.setPointSize(10)
        title_font.setBold(True)
        painter.setFont(title_font)
        painter.setPen(QColor("#edf3fb"))
        title_rect = QRectF(16, 8, self.WIDTH - 27, 48)
        painter.drawText(
            title_rect,
            Qt.AlignmentFlag.AlignLeft
            | Qt.AlignmentFlag.AlignVCenter
            | Qt.TextFlag.TextWordWrap,
            self.title,
        )

        context_font = QFont()
        context_font.setPointSize(8)
        painter.setFont(context_font)
        painter.setPen(QColor("#a4b1c1"))
        context_rect = QRectF(16, 61, self.WIDTH - 27, 36)
        painter.drawText(
            context_rect,
            Qt.AlignmentFlag.AlignLeft
            | Qt.AlignmentFlag.AlignTop
            | Qt.TextFlag.TextWordWrap,
            self.subtitle,
        )

    def itemChange(self, change, value):
        if change == QGraphicsObject.GraphicsItemChange.ItemSelectedHasChanged and value:
            self.selected_in_graph.emit(self.scene_id)
        return super().itemChange(change, value)


class NarrativeGraphView(QGraphicsView):
    """Graphics view with restrained zooming for a readable story map."""

    def wheelEvent(self, event) -> None:
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            factor = 1.15 if event.angleDelta().y() > 0 else 1 / 1.15
            self.scale(factor, factor)
            event.accept()
            return
        super().wheelEvent(event)


class StoryGraphPane(QWidget):
    """Render a StoryProject as navigable arc lanes and typed links.

    Main and diversion arc orders are independent. Diversion links and
    references are drawn separately from each arc's implied sequence. The
    ``Arcs`` menu controls lane visibility and collapse without changing the
    underlying project.
    """

    scene_selected = Signal(str)
    UNASSIGNED_LANE_ID = "__unassigned_lane__"

    def __init__(self, project: StoryProject, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.project = project
        self._settings = QSettings("Story Teller", "Story Teller")
        self._arc_colours_key = (
            "graph/arc_colours/" + quote(str(project.project_id), safe="")
        )
        self._arc_colours = self._load_arc_colours()
        # A scene can appear in more than one arc. Keep every visual occurrence
        # under the same stable scene ID so selection still targets one scene.
        self._nodes_by_scene_id: dict[str, list[StoryNode]] = {}
        self._syncing_selection = False
        self._selected_scene_id: str | None = None
        self._lane_headers: dict[str, QGraphicsItem] = {}
        self._lane_items: dict[str, list[QGraphicsItem]] = {}
        self._lane_names: dict[str, str] = {}
        self._lane_visible: dict[str, bool] = {}
        self._collapsed_lanes: set[str] = set()
        self._relationship_items: list[tuple[QGraphicsItem, tuple[str, ...]]] = []
        self.orientation = "horizontal"
        self._build_ui()
        self._build_graph()

    def _build_ui(self) -> None:
        """Create the graph header, relationship legend, and graphics view."""
        self.setObjectName("storyGraphPane")
        self.setMinimumWidth(410)
        self.setStyleSheet(
            """
            QWidget#storyGraphPane { background: #171b22; color: #e8edf5; }
            QLabel#graphTitle { font-size: 14px; font-weight: 700; }
            QLabel#graphMeta { color: #8e98a7; font-size: 11px; }
            QToolButton { color: #b9c3d0; border: 1px solid #343d4b; border-radius: 5px; padding: 5px 8px; }
            QToolButton:hover { background: #252c37; color: white; }
            QGraphicsView { border: 1px solid #303846; border-radius: 8px; background: #1c212a; }
            """
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 14)
        layout.setSpacing(10)

        header = QHBoxLayout()
        labels = QVBoxLayout()
        labels.setSpacing(2)
        title = QLabel("Narrative map")
        title.setObjectName("graphTitle")
        labels.addWidget(title)
        self.meta = QLabel(f"{len(self.project.arcs)} arcs  ·  {len(self.project.scenes)} scenes")
        self.meta.setObjectName("graphMeta")
        labels.addWidget(self.meta)
        header.addLayout(labels)
        header.addStretch()

        self.fit_button = QToolButton()
        self.fit_button.setText("Fit")
        self.fit_button.setToolTip("Fit the complete story map")
        self.fit_button.clicked.connect(self.fit_graph)
        header.addWidget(self.fit_button)
        self.orientation_button = QToolButton()
        self.orientation_button.setText("Layout ▾")
        self.orientation_button.setToolTip("Choose horizontal, vertical, or tree layout")
        self.orientation_button.clicked.connect(self._show_orientation_menu)
        header.addWidget(self.orientation_button)
        self.lanes_button = QToolButton()
        self.lanes_button.setText("Arcs ▾")
        self.lanes_button.setToolTip("Show, hide, or collapse story arcs")
        self.lanes_button.clicked.connect(self._show_lane_menu)
        header.addWidget(self.lanes_button)
        layout.addLayout(header)

        relationship_legend = QLabel(
            "Solid: sequence   ·   Dashed: diverges   ·   Dash-dot: returns   ·   Dotted: references"
        )
        relationship_legend.setObjectName("graphMeta")
        relationship_legend.setWordWrap(True)
        layout.addWidget(relationship_legend)

        self.scene = QGraphicsScene(self)
        self.scene.setSceneRect(-30, -50, 1370, 500)
        self.view = NarrativeGraphView(self.scene)
        self.view.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.view.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.view.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.view.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        layout.addWidget(self.view, stretch=1)

    def _build_graph(self) -> None:
        """Render each arc in its own lane, preserving its stored scene order."""
        scenes = {scene.scenes_id: scene for scene in self.project.scenes}
        arcs_by_id = {arc.arcs_id: arc for arc in self.project.arcs}
        arc_colours = {
            arc.arcs_id: self._arc_colour(arc) for arc in self.project.arcs
        }
        node_positions: dict[tuple[str, str], StoryNode] = {}
        main_arcs = [arc for arc in self.project.arcs if arc.arc_type is ArcType.MAIN]
        diversion_arcs = [arc for arc in self.project.arcs if arc.arc_type is ArcType.DIVERSION]
        ordered_arcs = main_arcs + diversion_arcs
        assigned_scene_ids: set[str] = set()

        lane_step = 170 if self.orientation == "horizontal" else 260
        node_step = 230 if self.orientation == "horizontal" else 128
        tree_center_x = 260
        tree_origins: dict[str, tuple[int, int]] = {}
        if self.orientation == "tree":
            main_arc = main_arcs[0] if main_arcs else None
            tree_origins.update(
                {arc.arcs_id: (tree_center_x, 42) for arc in main_arcs}
            )
            entry_indices: dict[str, int] = {}
            for arc in diversion_arcs:
                link = next(
                    (item for item in self.project.diversion_links
                     if item.destination_arc_id == arc.arcs_id),
                    None,
                )
                entry_index = 0
                if main_arc is not None and link is not None:
                    try:
                        entry_index = main_arc.scene_ids_in_order.index(link.entry_scene_id)
                    except ValueError:
                        pass
                entry_indices[arc.arcs_id] = entry_index
            tree_diversions = sorted(
                enumerate(diversion_arcs),
                key=lambda pair: (entry_indices[pair[1].arcs_id], pair[0]),
            )
            for branch_index, (_project_index, arc) in enumerate(tree_diversions):
                side = -1 if branch_index % 2 == 0 else 1
                side_column = branch_index // 2 + 1
                x = tree_center_x + side * lane_step * side_column
                tree_origins[arc.arcs_id] = (
                    x,
                    42 + (entry_indices[arc.arcs_id] + 1) * 150,
                )

        for lane_index, arc in enumerate(ordered_arcs):
            colour = arc_colours[arc.arcs_id]
            if self.orientation == "horizontal":
                lane_x, lane_y = 0, 72 + lane_index * lane_step
            elif self.orientation == "tree":
                lane_x, lane_y = tree_origins.get(arc.arcs_id, (tree_center_x, 42))
            else:
                lane_x, lane_y = lane_index * lane_step, 42
            # Keep the first occurrence so malformed persisted orders do not
            # create duplicate cards or sequence edges within this lane.
            ordered_scene_ids = list(dict.fromkeys(arc.scene_ids_in_order))
            valid_scene_ids = [scene_id for scene_id in ordered_scene_ids if scene_id in scenes]
            self._add_lane_header(
                arc.arcs_id,
                arc.arcs_name,
                len(valid_scene_ids),
                colour,
                lane_y,
                lane_x,
            )
            previous = None
            for position, scene_id in enumerate(valid_scene_ids):
                scene = scenes.get(scene_id)
                assigned_scene_ids.add(scene_id)
                node_x = position * node_step if self.orientation == "horizontal" else lane_x
                arc_node_step = (
                    150
                    if self.orientation == "tree"
                    else node_step
                )
                node_y = (
                    lane_y
                    if self.orientation == "horizontal"
                    else lane_y + position * arc_node_step
                )
                node = self._add_node(
                    scene_id,
                    arc.arcs_id,
                    scene.scenes_name,
                    scene.scenes_description or arc.arcs_name,
                    node_x,
                    node_y,
                    colour,
                )
                node_positions[(arc.arcs_id, scene_id)] = node
                if previous is not None:
                    self._add_edge(previous, node, colour, "", "sequence")
                previous = node
            if not valid_scene_ids:
                empty_label = self.scene.addText("No scenes in this arc")
                empty_label.setDefaultTextColor(QColor("#8e98a7"))
                empty_label.setPos(lane_x, lane_y + 18)
                empty_label.setZValue(1)
                self._register_lane_item(arc.arcs_id, empty_label)

        unassigned_scenes = [
            scene for scene in self.project.scenes
            if scene.scenes_id not in assigned_scene_ids
        ]
        if unassigned_scenes:
            lane_index = len(ordered_arcs)
            if self.orientation == "horizontal":
                lane_x, lane_y = 0, 72 + lane_index * lane_step
            elif self.orientation == "tree":
                lane_x = max([tree_center_x, *(x for x, _ in tree_origins.values())]) + lane_step
                lane_y = 42
            else:
                lane_x, lane_y = lane_index * lane_step, 42
            self._add_lane_header(
                self.UNASSIGNED_LANE_ID,
                "Unassigned scenes",
                len(unassigned_scenes),
                "#aeb8c6",
                lane_y,
                lane_x,
            )
            for position, scene in enumerate(unassigned_scenes):
                node_x = position * node_step if self.orientation == "horizontal" else lane_x
                node_y = lane_y if self.orientation == "horizontal" else lane_y + position * node_step
                self._add_node(
                    scene.scenes_id,
                    self.UNASSIGNED_LANE_ID,
                    scene.scenes_name,
                    scene.scenes_description,
                    node_x,
                    node_y,
                    "#8e98a7",
                )

        entry_link_counts: dict[tuple[str, str], int] = {}
        for link in self.project.diversion_links:
            key = (link.source_arc_id, link.entry_scene_id)
            entry_link_counts[key] = entry_link_counts.get(key, 0) + 1
        entry_link_positions: dict[tuple[str, str], int] = {}

        for link in self.project.diversion_links:
            source_arc = arcs_by_id.get(link.source_arc_id)
            destination_arc = arcs_by_id.get(link.destination_arc_id)
            if source_arc is None or destination_arc is None:
                continue
            entry_key = (link.source_arc_id, link.entry_scene_id)
            link_position = entry_link_positions.get(entry_key, 0)
            entry_link_positions[entry_key] = link_position + 1
            sibling_count = entry_link_counts[entry_key]
            route_offset = (link_position - (sibling_count - 1) / 2) * 26
            entry = node_positions.get((source_arc.arcs_id, link.entry_scene_id))
            diversion_scenes = list(dict.fromkeys(destination_arc.scene_ids_in_order))
            first = node_positions.get((destination_arc.arcs_id, diversion_scenes[0])) if diversion_scenes else None
            if entry is not None and first is not None:
                self._add_edge(
                    entry,
                    first,
                    arc_colours[destination_arc.arcs_id],
                    "diverges",
                    "diverges",
                    route_offset,
                )
            if link.return_scene_id and diversion_scenes:
                last = node_positions.get((destination_arc.arcs_id, diversion_scenes[-1]))
                target = node_positions.get((source_arc.arcs_id, link.return_scene_id))
                if last is not None and target is not None:
                    self._add_edge(
                        last,
                        target,
                        arc_colours[destination_arc.arcs_id],
                        "returns",
                        "returns",
                        route_offset,
                    )

        for edge in self.project.edges:
            if edge.edge_type is not EdgeType.REFERENCES:
                continue
            source = self._first_node_for(edge.edge_from)
            target = self._first_node_for(edge.edge_to)
            if source is not None and target is not None:
                self._add_edge(source, target, "#aeb8c6", "references", "references")

        if not self.project.scenes and not ordered_arcs:
            empty_label = self.scene.addText("No scenes yet")
            empty_label.setDefaultTextColor(QColor("#8e98a7"))
            empty_label.setPos(0, 0)
            empty_label.setZValue(1)
        self._apply_lane_states()
        self._update_scene_rect()
        self.fit_graph()

    def _add_node(
        self,
        scene_id: str,
        arc_id: str,
        title: str,
        subtitle: str,
        x: int,
        y: int,
        colour: str,
    ) -> StoryNode:
        node = StoryNode(scene_id, arc_id, title, subtitle, colour)
        node.setPos(x, y)
        node.selected_in_graph.connect(self._on_node_selected)
        self.scene.addItem(node)
        self._nodes_by_scene_id.setdefault(scene_id, []).append(node)
        self._register_lane_item(arc_id, node)
        return node

    def _add_lane_header(
        self, lane_id: str, name: str, scene_count: int, colour: str, y: int, x: int = 0
    ) -> None:
        header = self.scene.addText(f"{name}  ·  {scene_count} scene{'s' if scene_count != 1 else ''}")
        header.setDefaultTextColor(QColor(colour))
        font = QFont()
        font.setPointSize(9)
        font.setBold(True)
        header.setFont(font)
        header.setPos(x, y - 35)
        header.setZValue(1)
        self._lane_headers[lane_id] = header
        self._lane_names[lane_id] = name
        self._lane_visible[lane_id] = True
        self._lane_items.setdefault(lane_id, [])

    def _register_lane_item(self, lane_id: str, item: QGraphicsItem) -> None:
        self._lane_items.setdefault(lane_id, []).append(item)

    def _register_relationship_item(self, item: QGraphicsItem, start: StoryNode, end: StoryNode) -> None:
        lane_ids = tuple(dict.fromkeys((start.arc_id, end.arc_id)))
        self._relationship_items.append((item, lane_ids))

    def _on_node_selected(self, scene_id: str) -> None:
        self._selected_scene_id = scene_id
        if not self._syncing_selection:
            self.scene_selected.emit(scene_id)

    def _first_node_for(self, scene_id: str) -> StoryNode | None:
        nodes = self._nodes_by_scene_id.get(scene_id)
        return nodes[0] if nodes else None

    def _add_edge(
        self,
        start: StoryNode,
        end: StoryNode,
        colour: str,
        label: str,
        relationship: str,
        route_offset: float = 0,
    ) -> None:
        """Draw a labeled relationship from the edge of one card to another."""
        start_rect = start.mapRectToScene(start.boundingRect())
        end_rect = end.mapRectToScene(end.boundingRect())
        same_row = abs(start_rect.center().y() - end_rect.center().y()) < 1
        same_column = abs(start_rect.center().x() - end_rect.center().x()) < 1
        vertical_layout = self.orientation in {"vertical", "tree"}
        horizontal_sequence = relationship == "sequence" and not vertical_layout
        vertical_sequence = relationship == "sequence" and vertical_layout
        same_lane_reference = relationship == "references" and (
            same_row if not vertical_layout else same_column
        )

        if horizontal_sequence or (same_lane_reference and not vertical_layout):
            if end_rect.center().x() >= start_rect.center().x():
                start_point = QPointF(start_rect.right(), start_rect.center().y())
                end_point = QPointF(end_rect.left(), end_rect.center().y())
                direction = 1
            else:
                start_point = QPointF(start_rect.left(), start_rect.center().y())
                end_point = QPointF(end_rect.right(), end_rect.center().y())
                direction = -1
            control_offset = max(24, abs(end_point.x() - start_point.x()) * 0.45)
            control_one = QPointF(start_point.x() + direction * control_offset, start_point.y())
            control_two = QPointF(end_point.x() - direction * control_offset, end_point.y())
        elif vertical_sequence or (same_lane_reference and vertical_layout):
            if end_rect.center().y() >= start_rect.center().y():
                start_point = QPointF(start_rect.center().x(), start_rect.bottom())
                end_point = QPointF(end_rect.center().x(), end_rect.top())
                direction = 1
            else:
                start_point = QPointF(start_rect.center().x(), start_rect.top())
                end_point = QPointF(end_rect.center().x(), end_rect.bottom())
                direction = -1
            control_offset = max(24, abs(end_point.y() - start_point.y()) * 0.45)
            control_one = QPointF(
                start_point.x() + route_offset,
                start_point.y() + direction * control_offset,
            )
            control_two = QPointF(
                end_point.x() + route_offset,
                end_point.y() - direction * control_offset,
            )
        elif vertical_layout and not same_column:
            if end_rect.center().x() >= start_rect.center().x():
                start_point = QPointF(start_rect.right(), start_rect.center().y())
                end_point = QPointF(end_rect.left(), end_rect.center().y())
                direction = 1
            else:
                start_point = QPointF(start_rect.left(), start_rect.center().y())
                end_point = QPointF(end_rect.right(), end_rect.center().y())
                direction = -1
            control_offset = max(24, abs(end_point.x() - start_point.x()) * 0.45)
            control_one = QPointF(
                start_point.x() + direction * control_offset,
                start_point.y() + route_offset,
            )
            control_two = QPointF(
                end_point.x() - direction * control_offset,
                end_point.y() + route_offset,
            )
        elif end_rect.center().y() > start_rect.center().y():
            start_point = QPointF(start_rect.center().x(), start_rect.bottom())
            end_point = QPointF(end_rect.center().x(), end_rect.top())
            middle_y = (start_point.y() + end_point.y()) / 2
            control_one = QPointF(start_point.x() + route_offset, middle_y)
            control_two = QPointF(end_point.x() + route_offset, middle_y)
        else:
            start_point = QPointF(start_rect.center().x(), start_rect.top())
            end_point = QPointF(end_rect.center().x(), end_rect.bottom())
            middle_y = (start_point.y() + end_point.y()) / 2
            control_one = QPointF(start_point.x() + route_offset, middle_y)
            control_two = QPointF(end_point.x() + route_offset, middle_y)

        path = QPainterPath(start_point)
        path.cubicTo(control_one, control_two, end_point)
        edge = QGraphicsPathItem(path)
        pen = QPen(QColor(colour), 2)
        line_styles = {
            "sequence": Qt.PenStyle.SolidLine,
            "diverges": Qt.PenStyle.DashLine,
            "returns": Qt.PenStyle.DashDotLine,
            "references": Qt.PenStyle.DotLine,
        }
        pen.setStyle(line_styles[relationship])
        edge.setPen(pen)
        edge.setZValue(-1)
        self.scene.addItem(edge)
        self._register_relationship_item(edge, start, end)

        tangent_x = end_point.x() - control_two.x()
        tangent_y = end_point.y() - control_two.y()
        tangent_angle = atan2(tangent_y, tangent_x)
        arrow_length = 9
        arrow_half_width = 4
        base_x = end_point.x() - arrow_length * cos(tangent_angle)
        base_y = end_point.y() - arrow_length * sin(tangent_angle)
        perpendicular_x = arrow_half_width * sin(tangent_angle)
        perpendicular_y = -arrow_half_width * cos(tangent_angle)
        arrow = QGraphicsPolygonItem(
            QPolygonF(
                [
                    end_point,
                    QPointF(base_x + perpendicular_x, base_y + perpendicular_y),
                    QPointF(base_x - perpendicular_x, base_y - perpendicular_y),
                ]
            )
        )
        arrow.setBrush(QColor(colour))
        arrow.setPen(QPen(Qt.PenStyle.NoPen))
        arrow.setZValue(-1)
        self.scene.addItem(arrow)
        self._register_relationship_item(arrow, start, end)

        if label:
            text = self.scene.addText(label)
            text.setDefaultTextColor(QColor(colour))
            font = QFont()
            font.setPointSize(7)
            font.setItalic(True)
            text.setFont(font)
            label_bounds = text.boundingRect()
            label_point = path.pointAtPercent(0.5)
            text.setPos(label_point.x() - label_bounds.width() / 2, label_point.y() - label_bounds.height() - 2)
            text.setZValue(0)
            self._register_relationship_item(text, start, end)

    def focus_scene(self, scene_id: str) -> None:
        """Highlight every graph occurrence of a scene selected in another pane."""
        nodes = self._nodes_by_scene_id.get(scene_id)
        if not nodes:
            return
        self._selected_scene_id = scene_id
        # A scene may occur in multiple arcs; expose each occurrence so the
        # synchronized highlight is never hidden by lane visibility settings.
        for node in nodes:
            self._lane_visible[node.arc_id] = True
            self._collapsed_lanes.discard(node.arc_id)
        self._apply_lane_states()
        self._syncing_selection = True
        try:
            for candidates in self._nodes_by_scene_id.values():
                for candidate in candidates:
                    candidate.setSelected(candidate.scene_id == scene_id)
        finally:
            self._syncing_selection = False
        self.view.centerOn(nodes[0])

    def refresh_project(self, selected_scene_id: str | None = None) -> None:
        """Re-render the graph after a project edit, preserving lane controls."""
        visible = dict(self._lane_visible)
        collapsed = set(self._collapsed_lanes)
        selected = selected_scene_id or self._selected_scene_id
        self.scene.clear()
        self._nodes_by_scene_id.clear()
        self._lane_headers.clear()
        self._lane_items.clear()
        self._lane_names.clear()
        self._lane_visible.clear()
        self._collapsed_lanes.clear()
        self._relationship_items.clear()
        self.meta.setText(f"{len(self.project.arcs)} arcs  ·  {len(self.project.scenes)} scenes")
        self._build_graph()
        for lane_id, is_visible in visible.items():
            if lane_id in self._lane_visible:
                self._set_lane_visible(lane_id, is_visible)
        for lane_id in collapsed:
            if lane_id in self._lane_visible:
                self._set_lane_collapsed(lane_id, True)
        if selected:
            self.focus_scene(selected)

    def update_scene_description(self, scene_id: str, description: str) -> None:
        """Update scene node subtitles without rebuilding the graph or selection."""
        for node in self._nodes_by_scene_id.get(scene_id, []):
            node.subtitle = description
            node.setToolTip(f"{node.title}\n\n{description}" if description else node.title)
            node.update()

    def _update_scene_rect(self) -> None:
        bounds = self.scene.itemsBoundingRect().adjusted(-35, -25, 45, 35)
        self.scene.setSceneRect(bounds)

    def _show_lane_menu(self) -> None:
        menu = QMenu(self)
        collapse_all = QAction("Collapse all arcs", self)
        collapse_all.triggered.connect(lambda: self._set_all_lanes_collapsed(True))
        menu.addAction(collapse_all)
        expand_all = QAction("Expand all arcs", self)
        expand_all.triggered.connect(lambda: self._set_all_lanes_collapsed(False))
        menu.addAction(expand_all)
        menu.addSeparator()

        for lane_id, lane_name in self._lane_names.items():
            lane_menu = menu.addMenu(lane_name)

            if lane_id != self.UNASSIGNED_LANE_ID:
                colour_action = lane_menu.addAction("Change arc color…")
                colour_action.triggered.connect(
                    lambda _checked=False, key=lane_id: self._choose_arc_colour(key)
                )
                reset_colour = lane_menu.addAction("Reset arc color")
                reset_colour.setEnabled(lane_id in self._arc_colours)
                reset_colour.triggered.connect(
                    lambda _checked=False, key=lane_id: self._reset_arc_colour(key)
                )
                lane_menu.addSeparator()

            visible_action = lane_menu.addAction("Visible")
            visible_action.setCheckable(True)
            visible_action.setChecked(self._lane_visible.get(lane_id, True))
            visible_action.toggled.connect(
                lambda visible, key=lane_id: self._set_lane_visible(key, visible)
            )

            expanded_action = lane_menu.addAction("Expanded")
            expanded_action.setCheckable(True)
            expanded_action.setChecked(lane_id not in self._collapsed_lanes)
            expanded_action.toggled.connect(
                lambda expanded, key=lane_id: self._set_lane_collapsed(key, not expanded)
            )

        menu.exec(self.lanes_button.mapToGlobal(self.lanes_button.rect().bottomLeft()))

    def _default_arc_colour(self, arc) -> str:
        """Return the standard accent for an arc type."""
        return "#a66be8" if arc.arc_type is ArcType.DIVERSION else "#397fd4"

    def _arc_colour(self, arc) -> str:
        """Return a saved custom arc color or the type's default accent."""
        return self._arc_colours.get(arc.arcs_id, self._default_arc_colour(arc))

    def _load_arc_colours(self) -> dict[str, str]:
        """Load valid per-project arc colors from the user's local settings."""
        stored = self._settings.value(self._arc_colours_key, "{}")
        try:
            colours = json.loads(stored) if isinstance(stored, str) else stored
        except (TypeError, ValueError):
            return {}
        if not isinstance(colours, dict):
            return {}
        return {
            str(arc_id): QColor(str(value)).name()
            for arc_id, value in colours.items()
            if QColor(str(value)).isValid()
        }

    def _save_arc_colours(self) -> None:
        self._settings.setValue(
            self._arc_colours_key,
            json.dumps(self._arc_colours, sort_keys=True),
        )

    def _choose_arc_colour(self, arc_id: str) -> None:
        """Choose and persist an accent color for one story arc."""
        arc = next((item for item in self.project.arcs if item.arcs_id == arc_id), None)
        if arc is None:
            return
        colour = QColorDialog.getColor(
            QColor(self._arc_colour(arc)),
            self,
            f"Choose color for {arc.arcs_name}",
        )
        if not colour.isValid():
            return
        self._arc_colours[arc_id] = colour.name()
        self._save_arc_colours()
        self.refresh_project(self._selected_scene_id)

    def _reset_arc_colour(self, arc_id: str) -> None:
        """Remove a custom accent and restore the arc type's standard color."""
        if arc_id not in self._arc_colours:
            return
        self._arc_colours.pop(arc_id)
        self._save_arc_colours()
        self.refresh_project(self._selected_scene_id)

    def _show_orientation_menu(self) -> None:
        """Let the user choose whether arcs render as rows or columns."""
        menu = QMenu(self)
        for value, label in (
            ("horizontal", "Horizontal — arcs as rows"),
            ("vertical", "Vertical — arcs as columns"),
            ("tree", "Tree — first scene is root"),
        ):
            action = menu.addAction(label)
            action.setCheckable(True)
            action.setChecked(self.orientation == value)
            action.triggered.connect(
                lambda _checked=False, selected=value: self.set_orientation(selected)
            )
        menu.exec(
            self.orientation_button.mapToGlobal(
                self.orientation_button.rect().bottomLeft()
            )
        )

    def set_orientation(self, orientation: str) -> None:
        """Rebuild the graph in the selected orientation, preserving lane state."""
        if orientation not in {"horizontal", "vertical", "tree"}:
            raise ValueError("Orientation must be 'horizontal', 'vertical', or 'tree'")
        if orientation == self.orientation:
            return
        self.orientation = orientation
        self.refresh_project(self._selected_scene_id)

    def _set_all_lanes_collapsed(self, collapsed: bool) -> None:
        self._collapsed_lanes = set(self._lane_names) if collapsed else set()
        self._apply_lane_states()
        self._refit_visible_graph()

    def _set_lane_visible(self, lane_id: str, visible: bool) -> None:
        self._lane_visible[lane_id] = visible
        self._apply_lane_states()
        self._refit_visible_graph()

    def _set_lane_collapsed(self, lane_id: str, collapsed: bool) -> None:
        if collapsed:
            self._collapsed_lanes.add(lane_id)
        else:
            self._collapsed_lanes.discard(lane_id)
        self._apply_lane_states()
        self._refit_visible_graph()

    def _apply_lane_states(self) -> None:
        for lane_id, header in self._lane_headers.items():
            visible = self._lane_visible.get(lane_id, True)
            header.setVisible(visible)
            lane_expanded = visible and lane_id not in self._collapsed_lanes
            for item in self._lane_items.get(lane_id, []):
                item.setVisible(lane_expanded)

        for item, lane_ids in self._relationship_items:
            should_show = all(
                self._lane_visible.get(lane_id, True)
                and lane_id not in self._collapsed_lanes
                for lane_id in lane_ids
            )
            item.setVisible(should_show)

        if self._selected_scene_id in self._nodes_by_scene_id:
            self._syncing_selection = True
            try:
                for scene_id, nodes in self._nodes_by_scene_id.items():
                    for node in nodes:
                        node.setSelected(scene_id == self._selected_scene_id)
            finally:
                self._syncing_selection = False

    def _refit_visible_graph(self) -> None:
        self._update_scene_rect()
        self.fit_graph()

    def fit_graph(self) -> None:
        """Fit currently visible graph items in the view without changing selection."""
        bounds = QRectF()
        for item in self.scene.items():
            if not item.isVisible():
                continue
            item_bounds = item.sceneBoundingRect()
            bounds = item_bounds if bounds.isNull() else bounds.united(item_bounds)
        if not bounds.isNull():
            self.view.fitInView(bounds.adjusted(-45, -35, 45, 35), Qt.AspectRatioMode.KeepAspectRatio)
