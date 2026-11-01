"""UI behavior tests for the project-backed story outline.

Example: with the shared ``ui_example_project`` fixture, searching for
``cistern`` reveals the matching scene under ``Mira's route``. Clearing search
restores the outline and its prior collapsed groups. Run with::

    python -m pytest tests/test_scene_list.py -q
"""

from PySide6.QtCore import Qt

from domain.models import StoryProject
from ui.scene_list import SceneListPane


def _tree_item_for_scene(outline: SceneListPane, scene_id: str):
    """Find an outline row by stable scene ID, not by its possibly duplicate title."""
    pending = [outline.tree.topLevelItem(i) for i in range(outline.tree.topLevelItemCount())]
    while pending:
        item = pending.pop()
        if item.data(0, Qt.ItemDataRole.UserRole) == scene_id:
            return item
        pending.extend(item.child(i) for i in range(item.childCount()))
    raise AssertionError(f"Scene {scene_id!r} is missing from the outline")


def test_outline_uses_arc_order_and_places_unassigned_scenes_in_their_group(
    qapp, ui_example_project
) -> None:
    """Build arc groups in model order and keep unassigned scenes discoverable."""
    outline = SceneListPane(ui_example_project)
    main_group = outline.tree.topLevelItem(0)

    assert main_group.text(0) == "Main story"
    assert [
        main_group.child(index).data(0, Qt.ItemDataRole.UserRole)
        for index in range(main_group.childCount())
    ] == ["main-b", "main-a", "main-c"]
    unassigned_group = next(
        outline.tree.topLevelItem(index)
        for index in range(outline.tree.topLevelItemCount())
        if outline.tree.topLevelItem(index).text(0) == "Unassigned scenes"
    )
    assert unassigned_group.child(0).data(0, Qt.ItemDataRole.UserRole) == "unassigned"


def test_search_matches_descriptions_and_shows_parent_arc(qapp, ui_example_project) -> None:
    """A description match reveals its scene and parent arc, not unrelated rows."""
    outline = SceneListPane(ui_example_project)
    target = _tree_item_for_scene(outline, "diversion-a2")
    target_parent = target.parent()
    unrelated = _tree_item_for_scene(outline, "main-a")

    outline.search.setText("hidden route lies")

    assert not target.isHidden()
    assert not target_parent.isHidden()
    assert target_parent.isExpanded()
    assert unrelated.isHidden()


def test_clearing_search_restores_previous_arc_expansion_state(
    qapp, ui_example_project
) -> None:
    """Search can temporarily expand a match without changing saved UI state."""
    outline = SceneListPane(ui_example_project)
    main_group = outline.tree.topLevelItem(0)
    main_group.setExpanded(False)

    outline.search.setText("leaves the city")
    assert main_group.isExpanded()

    outline.search.clear()

    assert not main_group.isExpanded()
    assert all(
        not _tree_item_for_scene(outline, scene_id).isHidden()
        for scene_id in ("main-a", "main-b", "main-c", "diversion-a2", "unassigned")
    )


def test_graph_requested_scene_clears_filter_expands_arc_and_emits_scene_id(
    qapp, ui_example_project
) -> None:
    """Cross-pane selection reveals filtered/collapsed scenes and emits their ID."""
    outline = SceneListPane(ui_example_project)
    selected_ids = []
    outline.scene_selected.connect(selected_ids.append)
    target = _tree_item_for_scene(outline, "diversion-a2")
    target.parent().setExpanded(False)
    outline.search.setText("no matching scene")

    outline.select_scene("diversion-a2")
    qapp.processEvents()

    assert outline.search.text() == ""
    assert target.parent().isExpanded()
    assert outline.tree.currentItem().data(0, Qt.ItemDataRole.UserRole) == "diversion-a2"
    assert selected_ids[-1] == "diversion-a2"


def test_missing_scene_reference_and_empty_project_have_clear_rows(
    qapp, ui_example_project
) -> None:
    """Broken references are visible placeholders and empty projects are explicit."""
    project = ui_example_project
    project.arcs[0].scene_ids_in_order.append("missing-scene")
    outline = SceneListPane(project)
    missing_rows = [
        outline.tree.topLevelItem(0).child(index)
        for index in range(outline.tree.topLevelItem(0).childCount())
        if "Missing scene: missing-scene" in outline.tree.topLevelItem(0).child(index).text(0)
    ]
    assert len(missing_rows) == 1
    assert not (missing_rows[0].flags() & Qt.ItemFlag.ItemIsSelectable)

    empty_outline = SceneListPane(
        StoryProject(project_id="empty", project_name="Empty", project_description="")
    )
    assert empty_outline.tree.topLevelItem(0).text(0) == "No scenes yet"
