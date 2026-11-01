"""Shared Qt setup and a compact project example for UI tests.

The example contains two diversions that share an entry point, an empty arc,
an unassigned scene, duplicate scene titles, and a reference edge. Run the UI
coverage with::

    python -m pytest tests/test_story_graph.py tests/test_scene_list.py -q
"""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

from domain.models import (
    ArcType,
    DiversionLink,
    EdgeType,
    StoryArc,
    StoryEdge,
    StoryProject,
    StoryScene,
)


@pytest.fixture(scope="session")
def qapp() -> QApplication:
    """Provide one headless Qt application instance for widget tests."""
    application = QApplication.instance() or QApplication([])
    yield application


@pytest.fixture
def ui_example_project() -> StoryProject:
    """Return a project that exercises arc ordering and outline edge cases.

    Example: ``StoryGraphPane(ui_example_project)`` should show the main arc,
    two independent diversion lanes, one empty lane, and one unassigned lane.
    The two scenes named ``Shared title`` must remain distinct by scene ID.
    """
    scenes = [
        StoryScene(
            scenes_id="main-a",
            scenes_name="Shared title",
            scenes_description="Mira leaves the city.",
        ),
        StoryScene(
            scenes_id="main-b",
            scenes_name="The crossing",
            scenes_description="The boats cross the river.",
        ),
        StoryScene(
            scenes_id="main-c",
            scenes_name="The return",
            scenes_description="Mira returns to the city.",
        ),
        StoryScene(
            scenes_id="diversion-a1",
            scenes_name="Shared title",
            scenes_description="Mira finds the old cistern.",
        ),
        StoryScene(
            scenes_id="diversion-a2",
            scenes_name="The sealed cistern",
            scenes_description="A hidden route lies below the cistern.",
        ),
        StoryScene(
            scenes_id="diversion-b1",
            scenes_name="A second route",
            scenes_description="Dira follows another trail.",
        ),
        StoryScene(
            scenes_id="unassigned",
            scenes_name="Loose note",
            scenes_description="Not yet placed in an arc.",
        ),
    ]
    arcs = [
        StoryArc(
            arcs_id="main",
            arcs_name="Main story",
            arcs_description="The main sequence.",
            arc_type=ArcType.MAIN,
            scene_ids_in_order=["main-b", "main-a", "main-c"],
        ),
        StoryArc(
            arcs_id="diversion-a",
            arcs_name="Mira's route",
            arcs_description="A parallel route.",
            arc_type=ArcType.DIVERSION,
            scene_ids_in_order=["diversion-a1", "diversion-a2"],
        ),
        StoryArc(
            arcs_id="diversion-b",
            arcs_name="Dira's route",
            arcs_description="Another parallel route.",
            arc_type=ArcType.DIVERSION,
            scene_ids_in_order=["diversion-b1"],
        ),
        StoryArc(
            arcs_id="empty",
            arcs_name="Empty arc",
            arcs_description="An arc without scenes.",
            arc_type=ArcType.DIVERSION,
        ),
    ]
    return StoryProject(
        project_id="ui-example",
        project_name="UI Example",
        project_description="An example for graph and outline tests.",
        scenes=scenes,
        arcs=arcs,
        diversion_links=[
            DiversionLink(
                link_id="link-a",
                source_arc_id="main",
                destination_arc_id="diversion-a",
                entry_scene_id="main-b",
                return_scene_id="main-c",
            ),
            DiversionLink(
                link_id="link-b",
                source_arc_id="main",
                destination_arc_id="diversion-b",
                entry_scene_id="main-b",
            ),
        ],
        edges=[
            StoryEdge(
                edge_id="reference-a",
                edge_from="diversion-a2",
                edge_to="main-a",
                edge_type=EdgeType.REFERENCES,
            )
        ],
    )
