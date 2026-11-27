"""Factories for new, blank Story Teller projects."""

from __future__ import annotations

from uuid import uuid4

from domain.models import ArcType, StoryArc, StoryProject


def create_new_project(name: str = "Untitled Story") -> StoryProject:
    """Return a fresh project with an empty main arc ready for new scenes."""
    project_token = uuid4().hex
    main_arc = StoryArc(
        arcs_id=f"arc-main-{project_token}",
        arcs_name="Main story",
        arcs_description="The main storyline.",
        arc_type=ArcType.MAIN,
    )
    return StoryProject(
        project_id=f"project-{project_token}",
        project_name=name,
        project_description="",
        arcs=[main_arc],
    )
