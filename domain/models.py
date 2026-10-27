from __future__ import annotations
from dataclasses import dataclass, field
from typing import Dict, List, Optional
from enum import Enum

class EdgeType(Enum):
    SEQUENCE = 1
    DIVERGES_TO = 2
    RETURNS_TO = 3
    REFERENCES = 4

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
class StoryProject:
    """
        Project Identification
    """
    project_id: str                             # Unqiue project id
    project_name: str                           # Project title
    project_description: str                    # Project story synopsis
    characters: List[Character] = field(default_factory=list)
    project_tags: List[str] = field(default_factory=list)
    scenes: List[StoryScene] = field(default_factory=list)
    arcs: List[StoryArc] = field(default_factory=list)
    edges: List[StoryEdge] = field(default_factory=list)

@dataclass(kw_only=True)
class StoryArc:
    """
        Arcs Identification
    """
    arcs_id: str                                # Unique arcs id
    arcs_name: str                              # Arcs title
    arcs_description: str                       # Arcs synopsis
    character_ids: List[str] = field(default_factory=list)                   # References to project character IDs
    arcs_tags: List[str] = field(default_factory=list)
    scene_ids_in_order: List[str] = field(default_factory=list)                # Ordered scene IDs, local to this arc
    arc_type: ArcType
    entry_scene_id: Optional[str] = None         # Main-arc scene where this diversion begins
    return_scene_id: Optional[str] = None        # Optional main-arc reconnection scene

@dataclass(kw_only=True)
class StoryScene:
    """
        Scenes Identification
    """
    scenes_id: str                              # Unique scenes id
    scenes_name: str                            # Scene title
    scenes_description: str                     # Scene synopsis
    character_ids: List[str] = field(default_factory=list)                    # References to project character IDs
    scenes_tags: List[str] = field(default_factory=list)                      # Scene tags
    scenes_dialogues: List[Dict[str, str]] = field(default_factory=list)      # Scene dialogues with actors, situation and environment characteristics
    scenes_prose: str                           # Scene content

@dataclass(kw_only=True)
class StoryEdge:
    """
        Edges Identification
    """
    edge_id: str                                # Unique edge id
    edge_from: str                              # Edge starting from node id
    edge_to: str                                # Edge ending on node id
    edge_type: EdgeType                         # Narrative meaning; graph styling belongs in the UI

@dataclass(kw_only=True)
class Character:
    """
        Characters Identification
    """
    character_id: str                           # Unique character id
    character_role: CharacterRole               # Enumeration of character role
    attributes: CharacterAttributes

@dataclass(kw_only=True)
class CharacterAttributes():
    """
        Character Attributes
    """
    name: str
    sex: str
    race: str
