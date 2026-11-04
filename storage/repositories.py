"""SQLite repository for saving and loading complete story projects."""

from __future__ import annotations

import json
import sqlite3
from collections import defaultdict
from typing import Iterable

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


class ProjectNotFoundError(LookupError):
    """Raised when a requested project is not stored in this database."""


class ProjectRepository:
    """Persist one complete ``StoryProject`` through an existing connection.

    The repository does not open or close the connection; that lifecycle
    belongs to ``storage.database.DBConnection``. Saving replaces the stored
    snapshot for the same project ID within one SQLite transaction.
    """

    def __init__(self, connection: sqlite3.Connection):
        """Create a repository bound to an already-open SQLite connection."""
        self.connection = connection

    @classmethod
    def validate_project(cls, project: StoryProject) -> None:
        """Validate a project without opening or writing a database.

        Archive import/export uses this public entry point to share the same
        integrity rules as SQLite persistence.

        Example::

            ProjectRepository.validate_project(create_sample_project())
        """
        cls._validate_project(project)

    def save(self, project: StoryProject) -> None:
        """Validate and atomically save the entire project snapshot.

        Existing project data is replaced only when the stored project ID
        matches ``project.project_id``. The connection is left open for the
        caller.

        Raises:
            ValueError: If the project is invalid or this database belongs to
                another project.
            RuntimeError: If SQLite cannot persist the project.
        """
        self._validate_project(project)

        try:
            with self.connection:
                stored_ids = [
                    row[0]
                    for row in self.connection.execute(
                        "SELECT id FROM story_projects"
                    )
                ]
                if stored_ids and stored_ids != [project.project_id]:
                    raise ValueError(
                        "This database already contains a different project"
                    )

                if stored_ids:
                    self._delete_project_contents(project.project_id)
                    self.connection.execute(
                        "UPDATE story_projects SET name = ?, description = ? "
                        "WHERE id = ?",
                        (
                            project.project_name,
                            project.project_description,
                            project.project_id,
                        ),
                    )
                else:
                    self.connection.execute(
                        "INSERT INTO story_projects (id, name, description) "
                        "VALUES (?, ?, ?)",
                        (
                            project.project_id,
                            project.project_name,
                            project.project_description,
                        ),
                    )

                self._insert_project_contents(project)
        except ValueError:
            raise
        except sqlite3.Error as exc:
            raise RuntimeError(
                f"Could not save project {project.project_id!r}"
            ) from exc

    def load(self, project_id: str) -> StoryProject:
        """Load a project and reconstruct its domain dataclasses.

        Arc scene ordering is read from ``arc_scenes.position``. Collections
        without an explicit domain order are loaded deterministically by ID;
        tag lists are loaded alphabetically as specified by the storage design.

        Args:
            project_id: Stable ID of the project to load.

        Returns:
            A complete ``StoryProject`` detached from SQLite rows.

        Raises:
            ProjectNotFoundError: If no matching project exists.
            RuntimeError: If stored JSON, enum values, references, or SQL data
                cannot be reconstructed as a valid project.
        """
        try:
            project_row = self.connection.execute(
                "SELECT id, name, description FROM story_projects WHERE id = ?",
                (project_id,),
            ).fetchone()
            if project_row is None:
                raise ProjectNotFoundError(f"Project not found: {project_id}")

            characters = self._load_characters(project_id)
            scenes = self._load_scenes(project_id)
            arcs = self._load_arcs(project_id)
            diversion_links = self._load_diversion_links(project_id)
            edges = self._load_edges(project_id)
            project_tags = self._load_tag_names(
                "project_tags", "project_id", project_id
            )

            project = StoryProject(
                project_id=project_row["id"],
                project_name=project_row["name"],
                project_description=project_row["description"],
                characters=characters,
                project_tags=project_tags,
                scenes=scenes,
                arcs=arcs,
                diversion_links=diversion_links,
                edges=edges,
            )
            self._validate_project(project)
            return project
        except ProjectNotFoundError:
            raise
        except (sqlite3.Error, ValueError, TypeError, KeyError, json.JSONDecodeError) as exc:
            raise RuntimeError(
                f"Could not load a valid project {project_id!r}: {exc}"
            ) from exc

    def load_project(self) -> StoryProject:
        """Load the sole project stored in this project database.

        Each `.storydb` file is intended to contain one project. This method
        lets the application service open a file without querying storage
        details or already knowing the project's ID.

        Raises:
            ProjectNotFoundError: If no project has been saved in the database.
            RuntimeError: If the database unexpectedly contains multiple
                projects or cannot be queried.
        """
        try:
            rows = self.connection.execute(
                "SELECT id FROM story_projects ORDER BY id"
            ).fetchall()
        except sqlite3.Error as exc:
            raise RuntimeError("Could not identify the stored project") from exc

        if not rows:
            raise ProjectNotFoundError("No project is stored in this database")
        if len(rows) != 1:
            raise RuntimeError(
                "A project database must contain exactly one project; "
                f"found {len(rows)}"
            )
        return self.load(rows[0]["id"])

    def _delete_project_contents(self, project_id: str) -> None:
        """Delete a project's dependent rows before replacing its snapshot."""
        # These relationships use ON DELETE RESTRICT in the schema.
        self.connection.execute(
            "DELETE FROM diversion_links WHERE project_id = ?", (project_id,)
        )
        self.connection.execute(
            "DELETE FROM story_edges WHERE project_id = ?", (project_id,)
        )

        # Remaining association/order rows cascade from their parent records.
        self.connection.execute(
            "DELETE FROM story_arcs WHERE project_id = ?", (project_id,)
        )
        self.connection.execute(
            "DELETE FROM story_scenes WHERE project_id = ?", (project_id,)
        )
        self.connection.execute(
            "DELETE FROM characters WHERE project_id = ?", (project_id,)
        )
        self.connection.execute("DELETE FROM tags WHERE project_id = ?", (project_id,))

    def _insert_project_contents(self, project: StoryProject) -> None:
        """Insert all project-owned records and their relationship rows."""
        project_id = project.project_id

        self.connection.executemany(
            "INSERT INTO characters "
            "(id, project_id, role, name, sex, race) VALUES (?, ?, ?, ?, ?, ?)",
            [
                (
                    character.character_id,
                    project_id,
                    character.character_role.name,
                    character.attributes.name,
                    character.attributes.sex,
                    character.attributes.race,
                )
                for character in project.characters
            ],
        )

        self.connection.executemany(
            "INSERT INTO story_scenes "
            "(id, project_id, name, description, prose, dialogues_json) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            [
                (
                    scene.scenes_id,
                    project_id,
                    scene.scenes_name,
                    scene.scenes_description,
                    scene.scenes_prose,
                    json.dumps(
                        scene.scenes_dialogues,
                        ensure_ascii=False,
                        separators=(",", ":"),
                    ),
                )
                for scene in project.scenes
            ],
        )

        self.connection.executemany(
            "INSERT INTO story_arcs (id, project_id, name, description, type) "
            "VALUES (?, ?, ?, ?, ?)",
            [
                (
                    arc.arcs_id,
                    project_id,
                    arc.arcs_name,
                    arc.arcs_description,
                    arc.arc_type.name,
                )
                for arc in project.arcs
            ],
        )

        tag_names = set(project.project_tags)
        for arc in project.arcs:
            tag_names.update(arc.arcs_tags)
        for scene in project.scenes:
            tag_names.update(scene.scenes_tags)

        tag_ids: dict[str, int] = {}
        for tag_name in sorted(tag_names):
            cursor = self.connection.execute(
                "INSERT INTO tags (project_id, name) VALUES (?, ?)",
                (project_id, tag_name),
            )
            tag_ids[tag_name] = int(cursor.lastrowid)

        self.connection.executemany(
            "INSERT INTO project_tags (project_id, tag_id) VALUES (?, ?)",
            [(project_id, tag_ids[name]) for name in project.project_tags],
        )
        self.connection.executemany(
            "INSERT INTO arc_tags (project_id, arc_id, tag_id) VALUES (?, ?, ?)",
            [
                (project_id, arc.arcs_id, tag_ids[tag])
                for arc in project.arcs
                for tag in arc.arcs_tags
            ],
        )
        self.connection.executemany(
            "INSERT INTO scene_tags (project_id, scene_id, tag_id) "
            "VALUES (?, ?, ?)",
            [
                (project_id, scene.scenes_id, tag_ids[tag])
                for scene in project.scenes
                for tag in scene.scenes_tags
            ],
        )

        self.connection.executemany(
            "INSERT INTO arc_scenes (project_id, arc_id, scene_id, position) "
            "VALUES (?, ?, ?, ?)",
            [
                (project_id, arc.arcs_id, scene_id, position)
                for arc in project.arcs
                for position, scene_id in enumerate(arc.scene_ids_in_order)
            ],
        )
        self.connection.executemany(
            "INSERT INTO scene_characters (project_id, scene_id, character_id) "
            "VALUES (?, ?, ?)",
            [
                (project_id, scene.scenes_id, character_id)
                for scene in project.scenes
                for character_id in scene.character_ids
            ],
        )
        self.connection.executemany(
            "INSERT INTO arc_characters (project_id, arc_id, character_id) "
            "VALUES (?, ?, ?)",
            [
                (project_id, arc.arcs_id, character_id)
                for arc in project.arcs
                for character_id in arc.character_ids
            ],
        )

        self.connection.executemany(
            "INSERT INTO diversion_links "
            "(id, project_id, source_arc_id, destination_arc_id, entry_scene_id, "
            "return_scene_id, notes) VALUES (?, ?, ?, ?, ?, ?, ?)",
            [
                (
                    link.link_id,
                    project_id,
                    link.source_arc_id,
                    link.destination_arc_id,
                    link.entry_scene_id,
                    link.return_scene_id,
                    link.notes,
                )
                for link in project.diversion_links
            ],
        )
        self.connection.executemany(
            "INSERT INTO story_edges "
            "(id, project_id, source_scene_id, target_scene_id, type) "
            "VALUES (?, ?, ?, ?, ?)",
            [
                (
                    edge.edge_id,
                    project_id,
                    edge.edge_from,
                    edge.edge_to,
                    edge.edge_type.name,
                )
                for edge in project.edges
            ],
        )

    def _load_characters(self, project_id: str) -> list[Character]:
        """Load characters in deterministic ID order."""
        rows = self.connection.execute(
            "SELECT id, role, name, sex, race FROM characters "
            "WHERE project_id = ? ORDER BY id",
            (project_id,),
        )
        return [
            Character(
                character_id=row["id"],
                character_role=self._enum_value(
                    CharacterRole, row["role"], "character role"
                ),
                attributes=CharacterAttributes(
                    name=row["name"], sex=row["sex"], race=row["race"]
                ),
            )
            for row in rows
        ]

    def _load_scenes(self, project_id: str) -> list[StoryScene]:
        """Load scenes, prose, dialogue, tags, and character associations."""
        character_ids = self._load_associations(
            "scene_characters", "scene_id", "character_id", project_id
        )
        tags = self._load_owner_tags("scene_tags", "scene_id", project_id)
        rows = self.connection.execute(
            "SELECT id, name, description, prose, dialogues_json FROM story_scenes "
            "WHERE project_id = ? ORDER BY id",
            (project_id,),
        )

        scenes = []
        for row in rows:
            dialogues = json.loads(row["dialogues_json"])
            scenes.append(
                StoryScene(
                    scenes_id=row["id"],
                    scenes_name=row["name"],
                    scenes_description=row["description"],
                    character_ids=character_ids.get(row["id"], []),
                    scenes_tags=tags.get(row["id"], []),
                    scenes_dialogues=dialogues,
                    scenes_prose=row["prose"],
                )
            )
        return scenes

    def _load_arcs(self, project_id: str) -> list[StoryArc]:
        """Load arcs with their ordered scenes, tags, and character links."""
        scene_order: dict[str, list[str]] = defaultdict(list)
        for row in self.connection.execute(
            "SELECT arc_id, scene_id FROM arc_scenes "
            "WHERE project_id = ? ORDER BY arc_id, position",
            (project_id,),
        ):
            scene_order[row["arc_id"]].append(row["scene_id"])

        character_ids = self._load_associations(
            "arc_characters", "arc_id", "character_id", project_id
        )
        tags = self._load_owner_tags("arc_tags", "arc_id", project_id)
        rows = self.connection.execute(
            "SELECT id, name, description, type FROM story_arcs "
            "WHERE project_id = ? ORDER BY id",
            (project_id,),
        )
        return [
            StoryArc(
                arcs_id=row["id"],
                arcs_name=row["name"],
                arcs_description=row["description"],
                arc_type=self._enum_value(ArcType, row["type"], "arc type"),
                character_ids=character_ids.get(row["id"], []),
                arcs_tags=tags.get(row["id"], []),
                scene_ids_in_order=scene_order.get(row["id"], []),
            )
            for row in rows
        ]

    def _load_diversion_links(self, project_id: str) -> list[DiversionLink]:
        """Load diversion relationships in deterministic ID order."""
        rows = self.connection.execute(
            "SELECT id, source_arc_id, destination_arc_id, entry_scene_id, "
            "return_scene_id, notes FROM diversion_links "
            "WHERE project_id = ? ORDER BY id",
            (project_id,),
        )
        return [
            DiversionLink(
                link_id=row["id"],
                source_arc_id=row["source_arc_id"],
                destination_arc_id=row["destination_arc_id"],
                entry_scene_id=row["entry_scene_id"],
                return_scene_id=row["return_scene_id"],
                notes=row["notes"],
            )
            for row in rows
        ]

    def _load_edges(self, project_id: str) -> list[StoryEdge]:
        """Load explicit scene relationships in deterministic ID order."""
        rows = self.connection.execute(
            "SELECT id, source_scene_id, target_scene_id, type FROM story_edges "
            "WHERE project_id = ? ORDER BY id",
            (project_id,),
        )
        return [
            StoryEdge(
                edge_id=row["id"],
                edge_from=row["source_scene_id"],
                edge_to=row["target_scene_id"],
                edge_type=self._enum_value(EdgeType, row["type"], "edge type"),
            )
            for row in rows
        ]

    def _load_owner_tags(
        self, table: str, owner_column: str, project_id: str
    ) -> dict[str, list[str]]:
        """Load alphabetized tags indexed by arc or scene ID."""
        rows = self.connection.execute(
            f"SELECT assignments.{owner_column}, tags.name "
            f"FROM {table} AS assignments "
            "JOIN tags ON tags.project_id = assignments.project_id "
            "AND tags.id = assignments.tag_id "
            "WHERE assignments.project_id = ? "
            f"ORDER BY assignments.{owner_column}, tags.name COLLATE BINARY",
            (project_id,),
        )
        grouped: dict[str, list[str]] = defaultdict(list)
        for row in rows:
            grouped[row[0]].append(row[1])
        return grouped

    def _load_tag_names(
        self, table: str, owner_column: str, project_id: str
    ) -> list[str]:
        """Load alphabetized project tags from a fixed assignment table."""
        # Table and column names are internal constants at every call site.
        rows = self.connection.execute(
            f"SELECT tags.name FROM {table} "
            "JOIN tags ON tags.project_id = "
            f"{table}.project_id AND tags.id = {table}.tag_id "
            f"WHERE {table}.{owner_column} = ? "
            "ORDER BY tags.name COLLATE BINARY",
            (project_id,),
        )
        return [row[0] for row in rows]

    def _load_associations(
        self,
        table: str,
        owner_column: str,
        associated_column: str,
        project_id: str,
    ) -> dict[str, list[str]]:
        """Load character IDs grouped by their arc or scene owner."""
        rows = self.connection.execute(
            f"SELECT {owner_column}, {associated_column} FROM {table} "
            f"WHERE project_id = ? ORDER BY {owner_column}, {associated_column}",
            (project_id,),
        )
        grouped: dict[str, list[str]] = defaultdict(list)
        for row in rows:
            grouped[row[0]].append(row[1])
        return grouped

    @staticmethod
    def _enum_value(enum_type: type, value: str, label: str):
        """Convert a stored enum name to its member with a useful error."""
        try:
            return enum_type[value]
        except KeyError as exc:
            raise ValueError(f"Unsupported stored {label}: {value!r}") from exc

    @classmethod
    def _validate_project(cls, project: StoryProject) -> None:
        """Reject duplicate IDs, malformed fields, and broken project links."""
        cls._require_id(project.project_id, "project")
        cls._require_string(project.project_name, "project name")
        cls._require_string(project.project_description, "project description")

        character_ids = cls._unique_entity_ids(
            (character.character_id for character in project.characters),
            "characters",
        )
        scene_ids = cls._unique_entity_ids(
            (scene.scenes_id for scene in project.scenes), "scenes"
        )
        arc_ids = cls._unique_entity_ids(
            (arc.arcs_id for arc in project.arcs), "arcs"
        )
        cls._unique_entity_ids(
            (link.link_id for link in project.diversion_links), "diversion links"
        )
        cls._unique_entity_ids((edge.edge_id for edge in project.edges), "story edges")

        characters_by_id = {item.character_id: item for item in project.characters}
        scenes_by_id = {item.scenes_id: item for item in project.scenes}
        arcs_by_id = {item.arcs_id: item for item in project.arcs}

        for character in project.characters:
            if not isinstance(character.character_role, CharacterRole):
                raise ValueError(
                    f"Character {character.character_id!r} has an unsupported role"
                )
            if not isinstance(character.attributes, CharacterAttributes):
                raise ValueError(
                    f"Character {character.character_id!r} has invalid attributes"
                )
            for attribute in ("name", "sex", "race"):
                cls._require_string(
                    getattr(character.attributes, attribute),
                    f"character {character.character_id} {attribute}",
                )

        for scene in project.scenes:
            cls._require_string(scene.scenes_name, f"scene {scene.scenes_id} name")
            cls._require_string(
                scene.scenes_description, f"scene {scene.scenes_id} description"
            )
            cls._require_string(scene.scenes_prose, f"scene {scene.scenes_id} prose")
            cls._validate_unique_references(
                scene.character_ids, character_ids, f"scene {scene.scenes_id} characters"
            )
            cls._validate_tags(scene.scenes_tags, f"scene {scene.scenes_id}")
            cls._validate_dialogues(scene.scenes_dialogues, scene.scenes_id)

        main_arcs = [arc for arc in project.arcs if arc.arc_type is ArcType.MAIN]
        if project.arcs and len(main_arcs) != 1:
            raise ValueError(
                f"A project with arcs must have exactly one main arc; found {len(main_arcs)}"
            )

        for arc in project.arcs:
            if not isinstance(arc.arc_type, ArcType):
                raise ValueError(f"Arc {arc.arcs_id!r} has an unsupported type")
            cls._require_string(arc.arcs_name, f"arc {arc.arcs_id} name")
            cls._require_string(
                arc.arcs_description, f"arc {arc.arcs_id} description"
            )
            cls._validate_unique_references(
                arc.scene_ids_in_order, scene_ids, f"arc {arc.arcs_id} scene order"
            )
            cls._validate_unique_references(
                arc.character_ids, character_ids, f"arc {arc.arcs_id} characters"
            )
            cls._validate_tags(arc.arcs_tags, f"arc {arc.arcs_id}")

        diversion_destinations: set[str] = set()
        for link in project.diversion_links:
            source = arcs_by_id.get(link.source_arc_id)
            destination = arcs_by_id.get(link.destination_arc_id)
            if source is None:
                raise ValueError(
                    f"Diversion {link.link_id!r} references unknown source arc "
                    f"{link.source_arc_id!r}"
                )
            if destination is None:
                raise ValueError(
                    f"Diversion {link.link_id!r} references unknown destination arc "
                    f"{link.destination_arc_id!r}"
                )
            if source.arc_type is not ArcType.MAIN:
                raise ValueError("A diversion link source must be the main arc")
            if destination.arc_type is not ArcType.DIVERSION:
                raise ValueError("A diversion link destination must be a diversion arc")
            if link.destination_arc_id in diversion_destinations:
                raise ValueError(
                    f"Diversion arc {link.destination_arc_id!r} has multiple entry links"
                )
            diversion_destinations.add(link.destination_arc_id)

            if link.entry_scene_id not in scenes_by_id:
                raise ValueError(
                    f"Diversion {link.link_id!r} references unknown entry scene "
                    f"{link.entry_scene_id!r}"
                )
            if link.entry_scene_id not in source.scene_ids_in_order:
                raise ValueError("A diversion entry scene must belong to the main arc")
            cls._require_string(link.notes, f"diversion {link.link_id} notes")

            if link.return_scene_id is not None:
                if link.return_scene_id not in scenes_by_id:
                    raise ValueError(
                        f"Diversion {link.link_id!r} references unknown return scene "
                        f"{link.return_scene_id!r}"
                    )
                if link.return_scene_id not in source.scene_ids_in_order:
                    raise ValueError("A diversion return scene must belong to the main arc")
                entry_position = source.scene_ids_in_order.index(link.entry_scene_id)
                return_position = source.scene_ids_in_order.index(link.return_scene_id)
                if return_position <= entry_position:
                    raise ValueError(
                        "A diversion return scene must come after its entry scene"
                    )

        unlinked_diversions = {
            arc.arcs_id
            for arc in project.arcs
            if arc.arc_type is ArcType.DIVERSION
            and arc.arcs_id not in diversion_destinations
        }
        if unlinked_diversions:
            raise ValueError(
                "Every diversion arc must have an entry link: "
                f"{sorted(unlinked_diversions)}"
            )

        for edge in project.edges:
            if not isinstance(edge.edge_type, EdgeType):
                raise ValueError(f"Edge {edge.edge_id!r} has an unsupported type")
            if edge.edge_from not in scene_ids:
                raise ValueError(
                    f"Edge {edge.edge_id!r} has unknown source scene {edge.edge_from!r}"
                )
            if edge.edge_to not in scene_ids:
                raise ValueError(
                    f"Edge {edge.edge_id!r} has unknown target scene {edge.edge_to!r}"
                )

        cls._validate_tags(project.project_tags, "project")

    @staticmethod
    def _require_string(value: object, label: str) -> None:
        """Require a string value for a non-null text database column."""
        if not isinstance(value, str):
            raise ValueError(f"{label} must be a string")

    @classmethod
    def _require_id(cls, value: object, label: str) -> None:
        """Require a non-empty string identifier."""
        cls._require_string(value, f"{label} ID")
        if not value.strip():
            raise ValueError(f"{label} ID cannot be empty")

    @classmethod
    def _unique_entity_ids(cls, values: Iterable[str], label: str) -> set[str]:
        """Validate and collect unique IDs for one entity collection."""
        ids = list(values)
        for value in ids:
            cls._require_id(value, label)
        if len(ids) != len(set(ids)):
            raise ValueError(f"Duplicate IDs found in {label}")
        return set(ids)

    @classmethod
    def _validate_unique_references(
        cls, values: list[str], allowed: set[str], label: str
    ) -> None:
        """Check a list of references for valid, non-repeated IDs."""
        if not isinstance(values, list):
            raise ValueError(f"{label} must be a list")
        seen: set[str] = set()
        for value in values:
            cls._require_id(value, label)
            if value not in allowed:
                raise ValueError(f"{label} contains unknown ID {value!r}")
            if value in seen:
                raise ValueError(f"{label} contains duplicate ID {value!r}")
            seen.add(value)

    @classmethod
    def _validate_tags(cls, tags: list[str], owner: str) -> None:
        """Validate tag lists while allowing the same tag across owners."""
        if not isinstance(tags, list):
            raise ValueError(f"Tags for {owner} must be a list")
        seen: set[str] = set()
        for tag in tags:
            cls._require_string(tag, f"tag for {owner}")
            if not tag.strip():
                raise ValueError(f"Tag for {owner} cannot be empty")
            if tag in seen:
                raise ValueError(f"Duplicate tag {tag!r} for {owner}")
            seen.add(tag)

    @classmethod
    def _validate_dialogues(
        cls, dialogues: list[dict[str, str]], scene_id: str
    ) -> None:
        """Validate the JSON-compatible dialogue shape defined by the model."""
        if not isinstance(dialogues, list):
            raise ValueError(f"Dialogues for scene {scene_id!r} must be a list")
        for index, dialogue in enumerate(dialogues):
            if not isinstance(dialogue, dict):
                raise ValueError(
                    f"Dialogue {index} in scene {scene_id!r} must be an object"
                )
            if not all(
                isinstance(key, str) and isinstance(value, str)
                for key, value in dialogue.items()
            ):
                raise ValueError(
                    f"Dialogue {index} in scene {scene_id!r} must contain only "
                    "string keys and values"
                )
