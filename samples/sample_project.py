"""Canonical sample project used for demos and persistence examples.

Create a fresh project with :func:`create_sample_project` whenever needed;
the returned dataclasses and their lists are mutable and are not shared.
"""

from domain.models import (
    ArcType,
    Character,
    CharacterAttributes,
    CharacterRole,
    DiversionLink,
    EdgeType,
    StoryArc,
    StoryEdge,
    StoryProject,
    StoryScene,
)


def create_sample_project() -> StoryProject:
    """Return a complete, valid example project with a diversion arc.

    The project demonstrates a main sequence, an independently ordered
    diversion, an optional return point, tags, character links, dialogue,
    prose, and a cross-reference edge. It is suitable for repository save/load
    examples and manual UI demonstrations.
    """
    character = Character(
        character_id="character-mira",
        character_role=CharacterRole.HERO,
        attributes=CharacterAttributes(name="Mira", sex="female", race="human"),
    )
    character_dira = Character(
        character_id="character-dira",
        character_role=CharacterRole.ONE_OFF,
        attributes=CharacterAttributes(name="Dira", sex="male", race="human"),
    )
    scenes = [
        StoryScene(
            scenes_id="scene-1",
            scenes_name="The departure",
            scenes_description="Mira leaves the city.",
            character_ids=[character.character_id],
            scenes_tags=["opening", "urgent"],
            scenes_dialogues=[{"speaker": "Mira", "text": "Go."}],
            scenes_prose="The bells rang over the river.",
        ),
        StoryScene(
            scenes_id="scene-2",
            scenes_name="The crossing",
            scenes_description="The boats cross the river.",
            scenes_tags=["river"],
            scenes_prose="The current pulled at the boat.",
        ),
        StoryScene(
            scenes_id="scene-3",
            scenes_name="The return",
            scenes_description="Mira returns to the city.",
            scenes_prose="Smoke still covered the eastern wall.",
        ),
        StoryScene(
            scenes_id="scene-4",
            scenes_name="Below the city",
            scenes_description="Mira finds the old tunnels.",
            scenes_tags=["urgent"],
            scenes_prose="The old stones were cold.",
        ),
        StoryScene(
            scenes_id="scene-5",
            scenes_name="The sealed cistern",
            scenes_description="Mira discovers a hidden route beneath the cistern.",
            character_ids=[character.character_id],
            scenes_tags=["discovery"],
            scenes_prose=(
                "Behind the rusted gate, a narrow stair descended toward a quiet "
                "pool. Fresh footprints crossed the dust."
            ),
        ),
        StoryScene(
            scenes_id="scene-6",
            scenes_name="The map in ash",
            scenes_description="Mira finds evidence that explains the open gates.",
            character_ids=[character.character_id],
            scenes_tags=["revelation"],
            scenes_dialogues=[{"speaker": "Mira", "text": "They opened it for them."}],
            scenes_prose=(
                "A charcoal map lay beside the pool. The northern gate was marked "
                "from the inside, with a small crown drawn in the margin."
            ),
        ),
        StoryScene(
            scenes_id="scene-7",
            scenes_name="Somewhere in the other side of the story",
            scenes_description="Dira wakes from a dream of his origin.",
            character_ids=[character_dira.character_id],
            scenes_tags=["origin", "question"],
            scenes_dialogues=[{"speaker": "Dira", "text": "I can't keep denying these dreams. I need to know, about these dreams..about me"}],
            scenes_prose=(
                "Drecnhed and racinig heartbeat, after a haunting dream. "
                "Questions himself."
            ),
        ),
        StoryScene(
            scenes_id="scene-8",
            scenes_name="So many questions, no answers",
            scenes_description="Dira unknown of his origin, seeks out.",
            character_ids=[character_dira.character_id],
            scenes_tags=["origin", "question"],
            scenes_dialogues=[{"speaker": "Dira", "text": "Somewhere must have known...about me, about who I am"}],
            scenes_prose="Filled with determination and questions",
        ),
        StoryScene(
            scenes_id="scene-9",
            scenes_name="First step, unkown destination",
            scenes_description="Leaves the village.",
            character_ids=[character_dira.character_id],
            scenes_tags=["origin", "question"],
            scenes_dialogues=[{"speaker": "Dira", "text": "No answers here... everyone knows but seems igonring to answer"}],
            scenes_prose=(
                "Anger in heart with the villagers. "
                "Went out to an unknown world."
            ),
        ),
    ]
    arcs = [
        StoryArc(
            arcs_id="arc-main",
            arcs_name="Main story",
            arcs_description="The main sequence.",
            arc_type=ArcType.MAIN,
            character_ids=[character.character_id],
            arcs_tags=["primary"],
            scene_ids_in_order=["scene-1", "scene-2", "scene-3"],
        ),
        StoryArc(
            arcs_id="arc-side",
            arcs_name="Mira's diversion",
            arcs_description="A parallel route.",
            arc_type=ArcType.DIVERSION,
            scene_ids_in_order=["scene-4", "scene-5", "scene-6"],
        ),
        StoryArc(
            arcs_id="arc-side-2",
            arcs_name="Dira's Origin",
            arcs_description="A parallel route.",
            arc_type=ArcType.DIVERSION,
            scene_ids_in_order=["scene-7", "scene-8", "scene-9"],
        ),
    ]
    return StoryProject(
        project_id="project-ashen-city",
        project_name="The Ashen City",
        project_description="A story about a city under attack.",
        characters=[character_dira, character],
        project_tags=["fantasy", "war"],
        scenes=scenes,
        arcs=arcs,
        diversion_links=[
            DiversionLink(
                link_id="link-side",
                source_arc_id="arc-main",
                destination_arc_id="arc-side",
                entry_scene_id="scene-1",
                return_scene_id="scene-3",
                notes="Mira's route reconnects after the crossing.",
            ),
            DiversionLink(
                link_id="link-side-2",
                source_arc_id="arc-main",
                destination_arc_id="arc-side-2",
                entry_scene_id="scene-1",
                return_scene_id=None,
                notes="Dira's route for the unknown.",
            )
        ],
        edges=[
            StoryEdge(
                edge_id="edge-reference",
                edge_from="scene-4",
                edge_to="scene-2",
                edge_type=EdgeType.REFERENCES,
            )
        ],
    )
