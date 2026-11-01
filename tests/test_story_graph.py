"""UI behavior tests for graph lanes, relationships, and selection.

Example: the shared ``ui_example_project`` fixture has an intentionally
non-alphabetical main-arc order, two diversions from the same entry, one
optional return, a reference edge, an empty arc, and an unassigned scene.
Run this module with::

    python -m pytest tests/test_story_graph.py -q
"""

from collections import Counter

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGraphicsPathItem, QGraphicsTextItem

from ui.scene_editor import SceneEditorPane
from ui.scene_list import SceneListPane
from ui.story_graph import StoryGraphPane, StoryNode


def _nodes_for_arc(graph: StoryGraphPane, arc_id: str) -> list[StoryNode]:
    """Return rendered nodes for an arc in left-to-right visual order."""
    nodes = [
        node
        for occurrences in graph._nodes_by_scene_id.values()
        for node in occurrences
        if node.arc_id == arc_id
    ]
    return sorted(nodes, key=lambda node: node.pos().x())


def _tree_item_for_scene(outline: SceneListPane, scene_id: str):
    """Find a scene row by stable ID, independent of its display title."""
    pending = [outline.tree.topLevelItem(i) for i in range(outline.tree.topLevelItemCount())]
    while pending:
        item = pending.pop()
        if item.data(0, Qt.ItemDataRole.UserRole) == scene_id:
            return item
        pending.extend(item.child(i) for i in range(item.childCount()))
    raise AssertionError(f"Scene {scene_id!r} is missing from the outline")


def test_graph_uses_each_arc_order_and_keeps_other_sequences_unchanged(
    qapp, ui_example_project
) -> None:
    """Render every arc in its own lane using that arc's stored order."""
    project = ui_example_project
    original_orders = {
        arc.arcs_id: list(arc.scene_ids_in_order) for arc in project.arcs
    }

    graph = StoryGraphPane(project)

    assert [node.scene_id for node in _nodes_for_arc(graph, "main")] == [
        "main-b",
        "main-a",
        "main-c",
    ]
    assert [node.scene_id for node in _nodes_for_arc(graph, "diversion-a")] == [
        "diversion-a1",
        "diversion-a2",
    ]
    main_y = _nodes_for_arc(graph, "main")[0].pos().y()
    assert all(node.pos().y() > main_y for node in _nodes_for_arc(graph, "diversion-a"))
    assert all(node.pos().y() > main_y for node in _nodes_for_arc(graph, "diversion-b"))
    assert "unassigned" in graph._nodes_by_scene_id
    assert project.arcs[0].scene_ids_in_order == original_orders["main"]
    assert {arc.arcs_id: arc.scene_ids_in_order for arc in project.arcs} == original_orders


def test_relationship_kinds_have_distinct_styles_and_visible_labels(
    qapp, ui_example_project
) -> None:
    """Draw sequence, divergence, return, and reference edges distinctly."""
    graph = StoryGraphPane(ui_example_project)
    styles = Counter(
        item.pen().style()
        for item in graph.scene.items()
        if isinstance(item, QGraphicsPathItem)
    )
    labels = [
        item.toPlainText()
        for item in graph.scene.items()
        if isinstance(item, QGraphicsTextItem)
    ]

    assert styles[Qt.PenStyle.SolidLine] == 3
    assert styles[Qt.PenStyle.DashLine] == 2
    assert styles[Qt.PenStyle.DashDotLine] == 1
    assert styles[Qt.PenStyle.DotLine] == 1
    assert {"diverges", "returns", "references"} <= set(labels)
    assert sum(label == "returns" for label in labels) == 1


def test_duplicate_titles_still_select_the_correct_scene_in_every_pane(
    qapp, ui_example_project
) -> None:
    """Graph selection uses IDs, so duplicate titles do not select the wrong row."""
    project = ui_example_project
    outline = SceneListPane(project)
    editor = SceneEditorPane(project)
    graph = StoryGraphPane(project)
    outline.scene_selected.connect(editor.load_scene)
    outline.scene_selected.connect(graph.focus_scene)
    graph.scene_selected.connect(outline.select_scene)
    graph.scene_selected.connect(editor.load_scene)
    selected_ids = []
    outline.scene_selected.connect(selected_ids.append)

    graph._nodes_by_scene_id["diversion-a1"][0].setSelected(True)
    qapp.processEvents()

    assert editor._active_scene == "diversion-a1"
    assert outline.tree.currentItem().data(0, Qt.ItemDataRole.UserRole) == "diversion-a1"
    assert selected_ids[-1] == "diversion-a1"
    assert graph._selected_scene_id == "diversion-a1"


def test_outline_selection_focuses_graph_without_signal_feedback(
    qapp, ui_example_project
) -> None:
    """Outline selection highlights its graph node and opens the matching prose."""
    project = ui_example_project
    outline = SceneListPane(project)
    editor = SceneEditorPane(project)
    graph = StoryGraphPane(project)
    outline.scene_selected.connect(editor.load_scene)
    outline.scene_selected.connect(graph.focus_scene)
    graph.scene_selected.connect(outline.select_scene)
    graph.scene_selected.connect(editor.load_scene)
    graph_emissions = []
    graph.scene_selected.connect(graph_emissions.append)

    outline.select_scene("diversion-a2")
    qapp.processEvents()

    assert editor._active_scene == "diversion-a2"
    assert graph._selected_scene_id == "diversion-a2"
    assert all(node.isSelected() for node in graph._nodes_by_scene_id["diversion-a2"])
    assert graph_emissions == []


def test_empty_arcs_unassigned_scenes_and_empty_projects_are_rendered_clearly(
    qapp, ui_example_project
) -> None:
    """Keep empty and unassigned content visible, including a fully empty project."""
    graph = StoryGraphPane(ui_example_project)
    labels = {
        item.toPlainText()
        for item in graph.scene.items()
        if isinstance(item, QGraphicsTextItem)
    }
    assert "No scenes in this arc" in labels
    assert "Unassigned scenes  ·  1 scene" in labels

    from domain.models import StoryProject

    empty_project = StoryProject(
        project_id="empty",
        project_name="Empty",
        project_description="",
    )
    empty_graph = StoryGraphPane(empty_project)
    empty_labels = {
        item.toPlainText()
        for item in empty_graph.scene.items()
        if isinstance(item, QGraphicsTextItem)
    }
    assert "No scenes yet" in empty_labels


def test_lane_collapse_and_hide_preserve_selected_scene(qapp, ui_example_project) -> None:
    """Collapsed lanes retain their header; hidden lanes can be restored selected."""
    graph = StoryGraphPane(ui_example_project)
    graph.focus_scene("diversion-a1")
    header = graph._lane_headers["diversion-a"]
    node = graph._nodes_by_scene_id["diversion-a1"][0]

    graph._set_lane_collapsed("diversion-a", True)
    assert header.isVisible()
    assert not node.isVisible()
    assert graph._selected_scene_id == "diversion-a1"

    graph._set_lane_collapsed("diversion-a", False)
    assert node.isVisible() and node.isSelected()

    graph._set_lane_visible("diversion-a", False)
    assert not header.isVisible()
    assert graph._selected_scene_id == "diversion-a1"
    graph._set_lane_visible("diversion-a", True)
    assert header.isVisible() and node.isSelected()
