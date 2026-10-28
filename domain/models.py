from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional


class EdgeType(Enum):
    """Stored, user-created scene relationships not implied by arc structure."""

    REFERENCES = 1


class CharacterRole(Enum):
    HERO = 1
    VILLAIN = 2
    SUPPORTING = 3
    NPC = 4
    ONE_OFF = 5
    DLC_HERO = 11
    DLC_VILLAIN = 12
    DLC_SUPPORTING = 13
    DLC_NPC = 14
    DLC_ONE_OFF = 15


class ArcType(Enum):
    MAIN = 1
    DIVERSION = 2


@dataclass(kw_only=True)
class CharacterAttributes:
    name: str
    sex: str
    race: str


@dataclass(kw_only=True)
class Character:
    character_id: str
    character_role: CharacterRole
    attributes: CharacterAttributes


@dataclass(kw_only=True)
class StoryScene:
    scenes_id: str
    scenes_name: str
    scenes_description: str
    character_ids: List[str] = field(default_factory=list)
    scenes_tags: List[str] = field(default_factory=list)
    scenes_dialogues: List[Dict[str, str]] = field(default_factory=list)
    scenes_prose: str = ""


@dataclass(kw_only=True)
class StoryArc:
    arcs_id: str
    arcs_name: str
    arcs_description: str
    arc_type: ArcType
    character_ids: List[str] = field(default_factory=list)
    arcs_tags: List[str] = field(default_factory=list)
    scene_ids_in_order: List[str] = field(default_factory=list)


@dataclass(kw_only=True)
class DiversionLink:
    """Connect a main arc to one diversion and anchor it to main-arc scenes."""

    link_id: str
    source_arc_id: str
    destination_arc_id: str
    entry_scene_id: str
    return_scene_id: Optional[str] = None
    notes: str = ""


@dataclass(kw_only=True)
class StoryEdge:
    """An explicitly authored scene-to-scene reference relationship."""

    edge_id: str
    edge_from: str
    edge_to: str
    edge_type: EdgeType


@dataclass(kw_only=True)
class StoryProject:
    project_id: str
    project_name: str
    project_description: str
    characters: List[Character] = field(default_factory=list)
    project_tags: List[str] = field(default_factory=list)
    scenes: List[StoryScene] = field(default_factory=list)
    arcs: List[StoryArc] = field(default_factory=list)
    diversion_links: List[DiversionLink] = field(default_factory=list)
    # Only non-derived scene relationships belong here; arc order and diversion
    # links are represented by arcs and diversion_links respectively.
    edges: List[StoryEdge] = field(default_factory=list)
