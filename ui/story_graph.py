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
    """A scene graph exposing the main plot and its parallel diversion arc."""

    scene_selected = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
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
        meta = QLabel("Main plot  ·  Mira's diversion")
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
        self.scene.setSceneRect(-30, -50, 1370, 390)
        self.view = NarrativeGraphView(self.scene)
        self.view.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.view.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.view.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.view.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        layout.addWidget(self.view, stretch=1)

    def _build_sample_graph(self) -> None:
        main_colour = "#397fd4"
        diversion_colour = "#a66be8"
        city = self._add_node("The city is attacked", "Chapter 1 · Draft", 0, 65, main_colour)
        gate = self._add_node("The northern gate", "Chapter 1 · Planned", 230, 65, main_colour)
        depart = self._add_node("Mira stays behind", "Diversion point · Draft", 460, 65, main_colour)
        river = self._add_node("Across the river", "Chapter 2 · Planned", 690, 65, main_colour)
        returns = self._add_node("Mira returns", "Chapter 8 · Planned", 1040, 65, main_colour)

        undercity = self._add_node("Under the old city", "Mira's arc · Draft", 690, 240, diversion_colour)
        enemy_map = self._add_node("The enemy's map", "Mira's arc · Revised", 920, 240, diversion_colour)

        self._add_edge(city, gate, main_colour)
        self._add_edge(gate, depart, main_colour)
        self._add_edge(depart, river, main_colour)
        self._add_edge(river, returns, main_colour)
        self._add_edge(depart, undercity, diversion_colour, "diverts")
        self._add_edge(undercity, enemy_map, diversion_colour)
        self._add_edge(enemy_map, returns, diversion_colour, "reconnects")

        self.fit_graph()

    def _add_node(self, title: str, subtitle: str, x: int, y: int, colour: str) -> StoryNode:
        node = StoryNode(title, subtitle, colour)
        node.setPos(x, y)
        node.selected_in_graph.connect(self.scene_selected.emit)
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
