"""Application operations for editing a project and persisting each change."""

from __future__ import annotations

from copy import deepcopy
from uuid import uuid4

from domain.diversion_service import Diversion
from domain.models import ArcType, StoryArc, StoryProject, StoryScene
from services.project_service import ProjectService


class StoryEditingService:
    """Apply scene and diversion edits, saving them through ``ProjectService``.

    The service mutates the shared project model, delegates narrative rules to
    ``Diversion``, and optionally persists each operation through a project
    service. Structural changes are rolled back if persistence fails.
    """

    def __init__(self, project: StoryProject, persistence: ProjectService | None = None) -> None:
        """Bind editing operations to a project and optional persistence service."""
        self.project = project
        self.persistence = persistence

    def update_prose(self, scene_id: str, prose: str) -> None:
        """Replace a scene's prose and save the updated project snapshot."""
        scene = self._scene(scene_id)
        scene.scenes_prose = prose
        self._save()

    def update_description(self, scene_id: str, description: str) -> None:
        """Replace a scene's short outline description and persist the project."""
        before = deepcopy(self.project)
        self._scene(scene_id).scenes_description = description
        self._save_or_restore(before)

    def update_dialogues(self, scene_id: str, dialogues: list[dict[str, str]]) -> None:
        """Replace a scene's structured speaker lines and persist the project."""
        scene = self._scene(scene_id)
        before = deepcopy(self.project)
        scene.scenes_dialogues = deepcopy(dialogues)
        self._save_or_restore(before)

    def rename_scene(self, scene_id: str, name: str) -> None:
        """Rename a scene without changing its stable ID.

        Raises:
            ValueError: If the title is empty or the scene ID is unknown.
        """
        name = name.strip()
        if not name:
            raise ValueError("Scene title cannot be empty")
        before = deepcopy(self.project)
        self._scene(scene_id).scenes_name = name
        self._save_or_restore(before)

    def rename_arc(self, arc_id: str, name: str) -> None:
        """Rename an arc while preserving its stable ID and scene assignments."""
        name = name.strip()
        if not name:
            raise ValueError("Arc name cannot be empty")
        before = deepcopy(self.project)
        self._arc(arc_id).arcs_name = name
        self._save_or_restore(before)

    def create_scene(
        self,
        name: str,
        arc_id: str | None = None,
        after_scene_id: str | None = None,
    ) -> StoryScene:
        """Create a scene and optionally insert it into an arc.

        Args:
            name: Display title for the new scene.
            arc_id: Target arc ID, or ``None`` to leave the scene unassigned.
            after_scene_id: Optional scene in that arc after which to insert.

        Returns:
            The newly created scene with a generated stable ID.

        Raises:
            ValueError: If the title, arc, or insertion position is invalid.
        """
        name = name.strip()
        if not name:
            raise ValueError("Scene title cannot be empty")
        scene = StoryScene(
            scenes_id=f"scene-{uuid4().hex}",
            scenes_name=name,
            scenes_description="",
        )
        before = deepcopy(self.project)
        if arc_id is None:
            self.project.scenes.append(scene)
        else:
            arc = self._arc(arc_id)
            diversion = Diversion(self.project)
            if arc.arc_type is ArcType.DIVERSION:
                diversion.add_scene_to_diversion(arc_id, scene, after_scene_id)
            else:
                diversion.add_scene_to_arc(arc_id, scene, after_scene_id)
        self._save_or_restore(before)
        return scene

    def assign_scene_to_arc(self, arc_id: str, scene_id: str) -> None:
        """Assign an existing unassigned scene to an arc and persist it."""
        before = deepcopy(self.project)
        Diversion(self.project).assign_existing_scene_to_arc(arc_id, scene_id)
        self._save_or_restore(before)

    def move_scene_to_arc(self, source_arc_id: str, destination_arc_id: str, scene_id: str) -> None:
        """Move an existing scene between arcs and persist the new order."""
        before = deepcopy(self.project)
        Diversion(self.project).move_scene_between_arcs(
            source_arc_id, destination_arc_id, scene_id
        )
        self._save_or_restore(before)

    def create_diversion(self, name: str, entry_scene_id: str) -> StoryArc:
        """Create a diversion arc linked to a scene in the main arc.

        Raises:
            ValueError: If the name or entry scene violates diversion rules.
        """
        name = name.strip()
        if not name:
            raise ValueError("Diversion name cannot be empty")
        before = deepcopy(self.project)
        arc = Diversion(self.project).create_diversion(name, entry_scene_id)
        self._save_or_restore(before)
        return arc

    def create_diversion_with_scene(
        self, name: str, entry_scene_id: str, scene_name: str
    ) -> tuple[StoryArc, StoryScene]:
        """Create a diversion and its first scene as one persisted edit."""
        name = name.strip()
        scene_name = scene_name.strip()
        if not name:
            raise ValueError("Diversion name cannot be empty")
        if not scene_name:
            raise ValueError("Scene title cannot be empty")

        before = deepcopy(self.project)
        diversion = Diversion(self.project).create_diversion(name, entry_scene_id)
        scene = StoryScene(
            scenes_id=f"scene-{uuid4().hex}",
            scenes_name=scene_name,
            scenes_description="",
        )
        Diversion(self.project).add_scene_to_diversion(diversion.arcs_id, scene)
        self._save_or_restore(before)
        return diversion, scene

    def create_diversion_with_existing_scene(
        self, name: str, entry_scene_id: str, scene_id: str
    ) -> StoryArc:
        """Create a diversion and place an existing unassigned scene in it."""
        name = name.strip()
        if not name:
            raise ValueError("Diversion name cannot be empty")

        before = deepcopy(self.project)
        try:
            diversion = Diversion(self.project).create_diversion(name, entry_scene_id)
            Diversion(self.project).assign_existing_scene_to_arc(diversion.arcs_id, scene_id)
            self._save()
        except Exception:
            self._restore(before)
            raise
        return diversion

    def set_return_point(self, diversion_arc_id: str, return_scene_id: str | None) -> None:
        """Set or clear a diversion return point and persist the change.

        Raises:
            ValueError: If the diversion or requested return point is invalid.
        """
        before = deepcopy(self.project)
        Diversion(self.project).set_return_point(diversion_arc_id, return_scene_id)
        self._save_or_restore(before)

    def reorder_scene(self, arc_id: str, scene_id: str, new_index: int) -> None:
        """Reorder one scene within one arc, preserving other arc sequences.

        Raises:
            ValueError: If the move is invalid or breaks diversion anchors.
        """
        before = deepcopy(self.project)
        Diversion(self.project).reorder_scenes(arc_id, scene_id, new_index)
        self._save_or_restore(before)

    def _save_or_restore(self, before: StoryProject) -> None:
        """Persist a structural edit or restore the pre-edit project snapshot."""
        try:
            self._save()
        except Exception:
            self._restore(before)
            raise

    def _save(self) -> None:
        """Save through the active project service when a database is open."""
        if self.persistence is not None and self.persistence.current_project is not None:
            self.persistence.save(self.project)

    def _restore(self, snapshot: StoryProject) -> None:
        """Replace the shared project's fields with a saved snapshot."""
        self.project.__dict__.clear()
        self.project.__dict__.update(deepcopy(snapshot.__dict__))

    def _scene(self, scene_id: str) -> StoryScene:
        """Return a scene by stable ID or raise ``ValueError`` if absent."""
        for scene in self.project.scenes:
            if scene.scenes_id == scene_id:
                return scene
        raise ValueError(f"Scene not found: {scene_id}")

    def _arc(self, arc_id: str) -> StoryArc:
        """Return an arc by stable ID or raise ``ValueError`` if absent."""
        for arc in self.project.arcs:
            if arc.arcs_id == arc_id:
                return arc
        raise ValueError(f"Arc not found: {arc_id}")
