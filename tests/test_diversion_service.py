"""Domain tests for diversion arcs, links, ordering, and scene references.

Example:
    Run this file from the repository root with::

        python -m pytest -q tests/test_diversion_service.py

    A typical behavior checked here is that reordering a diversion scene only
    changes that diversion's order; the main arc and the diversion's entry and
    return anchors remain unchanged.
"""

import pytest

from domain.diversion_service import Diversion
from domain.models import (
    ArcType,
    DiversionLink,
    EdgeType,
    StoryArc,
    StoryEdge,
    StoryProject,
    StoryScene,
)


def make_scene(scene_id: str) -> StoryScene:
    """Build a small scene record for tests."""
    return StoryScene(
        scenes_id=scene_id,
        scenes_name=f"Scene {scene_id}",
        scenes_description="Test scene",
    )


@pytest.fixture
def sample_project() -> StoryProject:
    """A project with three main scenes and three diversion scenes."""
    main_ids = ["main-1", "main-2", "main-3"]
    diversion_ids = ["diversion-1", "diversion-2", "diversion-3"]
    main_arc = StoryArc(
        arcs_id="main-arc",
        arcs_name="Main story",
        arcs_description="The main sequence",
        arc_type=ArcType.MAIN,
        scene_ids_in_order=main_ids.copy(),
    )
    diversion_arc = StoryArc(
        arcs_id="diversion-arc",
        arcs_name="A parallel route",
        arcs_description="A separate sequence",
        arc_type=ArcType.DIVERSION,
        scene_ids_in_order=diversion_ids.copy(),
    )
    link = DiversionLink(
        link_id="link-1",
        source_arc_id=main_arc.arcs_id,
        destination_arc_id=diversion_arc.arcs_id,
        entry_scene_id="main-1",
        return_scene_id="main-3",
    )
    return StoryProject(
        project_id="project-1",
        project_name="Test story",
        project_description="A small story for domain tests",
        scenes=[make_scene(scene_id) for scene_id in main_ids + diversion_ids],
        arcs=[main_arc, diversion_arc],
        diversion_links=[link],
    )


@pytest.fixture
def service(sample_project: StoryProject) -> Diversion:
    """Provide a diversion service bound to the sample project."""
    return Diversion(sample_project)


def test_sample_project_has_three_scenes_per_arc(sample_project: StoryProject) -> None:
    """Verify the fixture models independent three-scene arcs and link anchors."""
    main_arc, diversion_arc = sample_project.arcs

    assert len(main_arc.scene_ids_in_order) == 3
    assert len(diversion_arc.scene_ids_in_order) == 3
    assert sample_project.diversion_links[0].entry_scene_id == "main-1"
    assert sample_project.diversion_links[0].return_scene_id == "main-3"


def test_create_diversion_adds_arc_and_link(service: Diversion, sample_project: StoryProject) -> None:
    """Creating a diversion adds an empty arc and its main-story entry link."""
    diversion = service.create_diversion("Mira's detour", "main-2")

    assert diversion in sample_project.arcs
    assert diversion.arc_type is ArcType.DIVERSION
    assert diversion.arcs_name == "Mira's detour"
    assert diversion.scene_ids_in_order == []

    link = next(
        item
        for item in sample_project.diversion_links
        if item.destination_arc_id == diversion.arcs_id
    )
    assert link.source_arc_id == "main-arc"
    assert link.entry_scene_id == "main-2"
    assert link.return_scene_id is None


def test_create_diversion_rejects_entry_outside_main_arc(
    service: Diversion, sample_project: StoryProject
) -> None:
    """Reject an entry scene that is not a member of the main arc."""
    sample_project.scenes.append(make_scene("unassigned-scene"))
    arc_count = len(sample_project.arcs)
    link_count = len(sample_project.diversion_links)

    with pytest.raises(ValueError, match="entry scene must belong to the main arc"):
        service.create_diversion("Invalid branch", "unassigned-scene")

    assert len(sample_project.arcs) == arc_count
    assert len(sample_project.diversion_links) == link_count


def test_form_diversion_link_connects_existing_arcs(
    service: Diversion, sample_project: StoryProject
) -> None:
    """Connect an existing diversion arc to a valid main-arc entry scene."""
    unlinked_diversion = StoryArc(
        arcs_id="unlinked-diversion",
        arcs_name="Unlinked route",
        arcs_description="",
        arc_type=ArcType.DIVERSION,
    )
    sample_project.arcs.append(unlinked_diversion)

    link = service.form_diversion_link("main-arc", "unlinked-diversion", "main-2")

    assert link in sample_project.diversion_links
    assert link.source_arc_id == "main-arc"
    assert link.destination_arc_id == "unlinked-diversion"
    assert link.entry_scene_id == "main-2"


@pytest.mark.parametrize(
    ("source_arc_id", "destination_arc_id"),
    [
        ("diversion-arc", "main-arc"),
        ("diversion-arc", "diversion-arc"),
    ],
)
def test_form_diversion_link_rejects_wrong_arc_types(
    service: Diversion,
    sample_project: StoryProject,
    source_arc_id: str,
    destination_arc_id: str,
) -> None:
    """Reject diversion links whose source or destination arc types are invalid."""
    before = list(sample_project.diversion_links)

    with pytest.raises(ValueError):
        service.form_diversion_link(source_arc_id, destination_arc_id, "main-2")

    assert sample_project.diversion_links == before


def test_add_scene_to_diversion_can_append_and_insert(
    service: Diversion, sample_project: StoryProject
) -> None:
    """Append or insert a scene in a diversion without changing other arcs."""
    service.add_scene_to_diversion("diversion-arc", make_scene("inserted"), "diversion-1")
    service.add_scene_to_diversion("diversion-arc", make_scene("appended"))

    diversion = next(arc for arc in sample_project.arcs if arc.arcs_id == "diversion-arc")
    assert diversion.scene_ids_in_order == [
        "diversion-1",
        "inserted",
        "diversion-2",
        "diversion-3",
        "appended",
    ]
    assert {scene.scenes_id for scene in sample_project.scenes} >= {"inserted", "appended"}


def test_add_scene_to_diversion_rejects_main_arc(
    service: Diversion, sample_project: StoryProject
) -> None:
    """Prevent the diversion-only helper from adding scenes to the main arc."""
    scene_count = len(sample_project.scenes)
    main_order = sample_project.arcs[0].scene_ids_in_order.copy()

    with pytest.raises(ValueError, match="only be added here to a diversion"):
        service.add_scene_to_diversion("main-arc", make_scene("new"))

    assert len(sample_project.scenes) == scene_count
    assert sample_project.arcs[0].scene_ids_in_order == main_order


def test_add_scene_rejects_duplicate_id_and_unknown_anchor(
    service: Diversion, sample_project: StoryProject
) -> None:
    """Reject duplicate scene IDs and insertion anchors outside the target arc."""
    scene_count = len(sample_project.scenes)
    diversion_order = sample_project.arcs[1].scene_ids_in_order.copy()

    with pytest.raises(ValueError, match="Scene ID already exists"):
        service.add_scene_to_diversion("diversion-arc", make_scene("diversion-1"))
    with pytest.raises(ValueError, match="insertion anchor"):
        service.add_scene_to_diversion(
            "diversion-arc", make_scene("new"), after_scene_id="not-in-arc"
        )

    assert len(sample_project.scenes) == scene_count
    assert sample_project.arcs[1].scene_ids_in_order == diversion_order


def test_reorder_changes_only_selected_arc_and_preserves_link_anchors(
    service: Diversion, sample_project: StoryProject
) -> None:
    """Reorder only the selected diversion and retain its main-arc anchors."""
    main_order = sample_project.arcs[0].scene_ids_in_order.copy()
    link = sample_project.diversion_links[0]

    service.reorder_scenes("diversion-arc", "diversion-3", 0)

    assert sample_project.arcs[0].scene_ids_in_order == main_order
    assert sample_project.arcs[1].scene_ids_in_order == [
        "diversion-3",
        "diversion-1",
        "diversion-2",
    ]
    assert (link.entry_scene_id, link.return_scene_id) == ("main-1", "main-3")


def test_reorder_main_arc_cannot_reverse_entry_and_return(
    service: Diversion, sample_project: StoryProject
) -> None:
    """Reject a main-arc reorder that would place its return before entry."""
    main_order = sample_project.arcs[0].scene_ids_in_order.copy()

    with pytest.raises(ValueError, match="before its entry"):
        service.reorder_scenes("main-arc", "main-3", 0)

    assert sample_project.arcs[0].scene_ids_in_order == main_order


def test_set_and_clear_return_point(service: Diversion, sample_project: StoryProject) -> None:
    """Set a valid later return scene, then clear it without deleting the arc."""
    link = sample_project.diversion_links[0]

    service.set_return_point("diversion-arc", "main-2")
    assert link.return_scene_id == "main-2"

    service.set_return_point("diversion-arc", None)
    assert link.return_scene_id is None
    assert "diversion-arc" in {arc.arcs_id for arc in sample_project.arcs}


@pytest.mark.parametrize("return_scene_id", ["main-1", "diversion-1", "missing-scene"])
def test_set_return_point_rejects_invalid_or_non_later_scene(
    service: Diversion,
    sample_project: StoryProject,
    return_scene_id: str,
) -> None:
    """Reject missing, non-main, or non-later return scenes without mutation."""
    link = sample_project.diversion_links[0]
    previous_return = link.return_scene_id

    with pytest.raises(ValueError):
        service.set_return_point("diversion-arc", return_scene_id)

    assert link.return_scene_id == previous_return


def test_set_return_point_rejects_non_diversion_arc(service: Diversion) -> None:
    """Return points can only be assigned through a diversion arc."""
    with pytest.raises(ValueError, match="only be set on a diversion"):
        service.set_return_point("main-arc", "main-3")


def test_delete_diversion_scene_preserves_main_order_and_link_anchors(
    service: Diversion, sample_project: StoryProject
) -> None:
    """Deleting a diversion scene preserves main order and link anchor IDs."""
    main_order = sample_project.arcs[0].scene_ids_in_order.copy()
    link = sample_project.diversion_links[0]

    deleted = service.delete_scene_from_arc("diversion-arc", "diversion-2")

    assert deleted.scenes_id == "diversion-2"
    assert "diversion-2" not in {scene.scenes_id for scene in sample_project.scenes}
    assert sample_project.arcs[1].scene_ids_in_order == ["diversion-1", "diversion-3"]
    assert sample_project.arcs[0].scene_ids_in_order == main_order
    assert (link.entry_scene_id, link.return_scene_id) == ("main-1", "main-3")


@pytest.mark.parametrize("scene_id", ["main-1", "main-3"])
def test_delete_rejects_diversion_link_anchor_scenes(
    service: Diversion, sample_project: StoryProject, scene_id: str
) -> None:
    """Protect main scenes used as diversion entry or return anchors."""
    main_order = sample_project.arcs[0].scene_ids_in_order.copy()

    with pytest.raises(ValueError, match="still referenced by"):
        service.delete_scene_from_arc("main-arc", scene_id)

    assert sample_project.arcs[0].scene_ids_in_order == main_order
    assert scene_id in {scene.scenes_id for scene in sample_project.scenes}


def test_delete_rejects_scene_referenced_by_story_edge(
    service: Diversion, sample_project: StoryProject
) -> None:
    """Protect a scene while a story edge still refers to it."""
    sample_project.edges.append(
        StoryEdge(
            edge_id="reference-1",
            edge_from="diversion-2",
            edge_to="main-2",
            edge_type=EdgeType.REFERENCES,
        )
    )

    with pytest.raises(ValueError, match="reference-1"):
        service.delete_scene_from_arc("diversion-arc", "diversion-2")

    assert "diversion-2" in sample_project.arcs[1].scene_ids_in_order


def test_find_scene_references_reports_arcs_edges_and_links(
    service: Diversion, sample_project: StoryProject
) -> None:
    """List the arc, edge, and diversion-link references to a scene."""
    sample_project.edges.append(
        StoryEdge(
            edge_id="reference-2",
            edge_from="main-1",
            edge_to="diversion-1",
            edge_type=EdgeType.REFERENCES,
        )
    )

    references = service.find_scene_references("main-1")

    assert any("Main story" in reference for reference in references)
    assert any("reference-2" in reference for reference in references)
    assert any("link-1" in reference and "entry" in reference for reference in references)
