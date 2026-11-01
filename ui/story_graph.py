"""Interactive narrative-map pane built with Qt's Graphics View framework."""

from __future__ import annotations

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QGraphicsObject,
    QGraphicsPathItem,
    QGraphicsScene,
    QGraphicsView,
    QHBoxLayout,
    QLabel,
    QToolButton,
    QVBoxLayout,
    QWidget,
)
from domain.models import ArcType, EdgeType, StoryProject


class StoryNode(QGraphicsObject):
    """A selectable card representing a scene in the story graph."""

    selected_in_graph = Signal(str)

    WIDTH = 178
    HEIGHT = 78

    def __init__(self, title: str, subtitle: str, colour: str = "#397fd4") -> None:
        super().__init__()
        self.title = title
        self.subtitle = subtitle
        self.colour = QColor(colour)
        self.setFlag(QGraphicsObject.GraphicsItemFlag.ItemIsSelectable)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(f"Open scene: {title}")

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
        painter.drawText(QRectF(16, 13, self.WIDTH - 27, 25), Qt.AlignmentFlag.AlignLeft, self.title)

        subtitle_font = QFont()
        subtitle_font.setPointSize(8)
        painter.setFont(subtitle_font)
        painter.setPen(QColor("#a4b1c1"))
        painter.drawText(QRectF(16, 43, self.WIDTH - 27, 18), Qt.AlignmentFlag.AlignLeft, self.subtitle)

    def itemChange(self, change, value):
        if change == QGraphicsObject.GraphicsItemChange.ItemSelectedHasChanged and value:
            self.selected_in_graph.emit(self.title)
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
    """A scene graph rendered from the supplied story project."""

    scene_selected = Signal(str)

    def __init__(self, project: StoryProject, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.project = project
        self._nodes: dict[str, StoryNode] = {}
        self._build_ui()
        self._build_sample_graph()

    def _build_ui(self) -> None:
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
        meta = QLabel(f"{len(self.project.arcs)} arcs  ·  {len(self.project.scenes)} scenes")
        meta.setObjectName("graphMeta")
        labels.addWidget(meta)
        header.addLayout(labels)
        header.addStretch()

        self.fit_button = QToolButton()
        self.fit_button.setText("Fit")
        self.fit_button.setToolTip("Fit the complete story map")
        self.fit_button.clicked.connect(self.fit_graph)
        header.addWidget(self.fit_button)
        layout.addLayout(header)

        self.scene = QGraphicsScene(self)
        self.scene.setSceneRect(-30, -50, 1370, 500)
        self.view = NarrativeGraphView(self.scene)
        self.view.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.view.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.view.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.view.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        layout.addWidget(self.view, stretch=1)

    def _build_sample_graph(self) -> None:
        """Lay out each arc independently and draw its narrative links."""
        main_colour = "#397fd4"
        diversion_colour = "#a66be8"
        scenes = {scene.scenes_id: scene for scene in self.project.scenes}
        arcs_by_id = {arc.arcs_id: arc for arc in self.project.arcs}
        node_positions: dict[tuple[str, str], StoryNode] = {}
        diversion_arcs = [arc for arc in self.project.arcs if arc.arc_type is ArcType.DIVERSION]

        for arc in self.project.arcs:
            is_diversion = arc.arc_type is ArcType.DIVERSION
            colour = diversion_colour if is_diversion else main_colour
            lane = diversion_arcs.index(arc) + 1 if is_diversion else 0
            y = 65 + lane * 170
            previous = None
            for position, scene_id in enumerate(arc.scene_ids_in_order):
                scene = scenes.get(scene_id)
                if scene is None:
                    continue
                node = self._add_node(
                    scene_id,
                    scene.scenes_name,
                    arc.arcs_name,
                    position * 230,
                    y,
                    colour,
                )
                node_positions[(arc.arcs_id, scene_id)] = node
                self._nodes.setdefault(scene_id, node)
                if previous is not None:
                    self._add_edge(previous, node, colour)
                previous = node

        for link in self.project.diversion_links:
            source_arc = arcs_by_id.get(link.source_arc_id)
            destination_arc = arcs_by_id.get(link.destination_arc_id)
            if source_arc is None or destination_arc is None:
                continue
            entry = node_positions.get((source_arc.arcs_id, link.entry_scene_id))
            diversion_scenes = destination_arc.scene_ids_in_order
            first = node_positions.get((destination_arc.arcs_id, diversion_scenes[0])) if diversion_scenes else None
            if entry is not None and first is not None:
                self._add_edge(entry, first, diversion_colour, "diverts")
            if link.return_scene_id and diversion_scenes:
                last = node_positions.get((destination_arc.arcs_id, diversion_scenes[-1]))
                target = node_positions.get((source_arc.arcs_id, link.return_scene_id))
                if last is not None and target is not None:
                    self._add_edge(last, target, diversion_colour, "returns")

        for edge in self.project.edges:
            if edge.edge_type is not EdgeType.REFERENCES:
                continue
            source = self._nodes.get(edge.edge_from)
            target = self._nodes.get(edge.edge_to)
            if source is not None and target is not None:
                self._add_edge(source, target, "#7e8999", "references")

        self.fit_graph()

    def _add_node(
        self, scene_id: str, title: str, subtitle: str, x: int, y: int, colour: str
    ) -> StoryNode:
        node = StoryNode(title, subtitle, colour)
        node.setPos(x, y)
        node.selected_in_graph.connect(lambda _title, value=scene_id: self.scene_selected.emit(value))
        self.scene.addItem(node)
        self._nodes[title] = node
        return node

    def _add_edge(self, start: StoryNode, end: StoryNode, colour: str, label: str = "") -> None:
        start_point = start.pos() + start.boundingRect().center()
        end_point = end.pos() + end.boundingRect().center()
        path = QPainterPath(start_point)
        control_x = (start_point.x() + end_point.x()) / 2
        path.cubicTo(
            control_x,
            start_point.y(),
            control_x,
            end_point.y(),
            end_point.x(),
            end_point.y(),
        )

        edge = QGraphicsPathItem(path)
        pen = QPen(QColor(colour), 2)
        pen.setStyle(Qt.PenStyle.DashLine if label else Qt.PenStyle.SolidLine)
        edge.setPen(pen)
        edge.setZValue(-1)
        self.scene.addItem(edge)

        if label:
            text = self.scene.addText(label)
            text.setDefaultTextColor(QColor(colour))
            font = QFont()
            font.setPointSize(8)
            font.setItalic(True)
            text.setFont(font)
            text.setPos(control_x - 30, (start_point.y() + end_point.y()) / 2 - 16)
            text.setZValue(0)

    def focus_scene(self, title: str) -> None:
        """Highlight a scene selected from the outline without moving the viewport."""
        node = self._nodes.get(title)
        if not node:
            return
        self.scene.blockSignals(True)
        for candidate in self._nodes.values():
            candidate.setSelected(candidate is node)
        self.scene.blockSignals(False)

    def fit_graph(self) -> None:
        self.view.fitInView(self.scene.itemsBoundingRect().adjusted(-45, -35, 45, 35), Qt.AspectRatioMode.KeepAspectRatio)
