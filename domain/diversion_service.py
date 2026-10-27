from __future__ import annotations

from uuid import uuid4

from .models import ArcType, StoryArc, StoryProject, StoryScene


class Diversion:
    """Operations for creating and editing arcs in an existing project."""

    def __init__(self, project: StoryProject) -> None:
        self.project_pointer = project

    def __find_arc(self, arc_id: str) -> StoryArc:
        for arc in self.project_pointer.arcs:
            if arc.arcs_id == arc_id:
                return arc
        raise ValueError(f"Arc not found: {arc_id}")

    def __find_scene(self, scene_id: str) -> StoryScene:
        for scene in self.project_pointer.scenes:
            if scene.scenes_id == scene_id:
                return scene
        raise ValueError(f"Scene not found: {scene_id}")

    def __main_arc(self) -> StoryArc:
        main_arcs = [arc for arc in self.project_pointer.arcs if arc.arc_type is ArcType.MAIN]
        if len(main_arcs) != 1:
            raise ValueError(f"Expected exactly one main arc; found {len(main_arcs)}")
        return main_arcs[0]

    def create_diversion(self, name: str, entry_scene_id: str) -> StoryArc:
        if not name.strip():
            raise ValueError("Diversion name cannot be empty")

        main_arc = self.__main_arc()
        self.__find_scene(entry_scene_id)
        if entry_scene_id not in main_arc.scene_ids_in_order:
            raise ValueError("The diversion entry scene must belong to the main arc")

        diversion = StoryArc(
            arcs_id=str(uuid4()),
            arcs_name=name,
            arcs_description="",
            arc_type=ArcType.DIVERSION,
            entry_scene_id=entry_scene_id,
        )
        self.project_pointer.arcs.append(diversion)
        return diversion

    def add_scene_to_arc(
        self,
        arc_id: str,
        scene: StoryScene,
        after_scene_id: str | None = None,
    ) -> None:
        arc = self.__find_arc(arc_id)
        if any(existing.scenes_id == scene.scenes_id for existing in self.project_pointer.scenes):
            raise ValueError(f"Scene ID already exists: {scene.scenes_id}")

        if after_scene_id is None:
            insert_at = len(arc.scene_ids_in_order)
        else:
            try:
                insert_at = arc.scene_ids_in_order.index(after_scene_id) + 1
            except ValueError as exc:
                raise ValueError("The insertion anchor must belong to the target arc") from exc

        # Validate before changing either collection.
        self.project_pointer.scenes.append(scene)
        arc.scene_ids_in_order.insert(insert_at, scene.scenes_id)

    def reorder_scenes(self, arc_id: str, scene_id: str, new_index: int) -> None:
        arc = self.__find_arc(arc_id)
        if scene_id not in arc.scene_ids_in_order:
            raise ValueError("The scene must belong to the target arc")
        if not 0 <= new_index < len(arc.scene_ids_in_order):
            raise ValueError("new_index is outside the arc's scene order")

        arc.scene_ids_in_order.remove(scene_id)
        arc.scene_ids_in_order.insert(new_index, scene_id)

    def set_return_point(
        self, diversion_arc_id: str, return_scene_id: str | None
    ) -> None:
        diversion = self.__find_arc(diversion_arc_id)
        if diversion.arc_type is not ArcType.DIVERSION:
            raise ValueError("A return point can only be set on a diversion arc")

        if return_scene_id is None:
            diversion.return_scene_id = None
            return

        main_arc = self.__main_arc()
        self.__find_scene(return_scene_id)
        if return_scene_id not in main_arc.scene_ids_in_order:
            raise ValueError("The return scene must belong to the main arc")
        if diversion.entry_scene_id not in main_arc.scene_ids_in_order:
            raise ValueError("The diversion must have a valid main-arc entry scene")

        entry_index = main_arc.scene_ids_in_order.index(diversion.entry_scene_id)
        return_index = main_arc.scene_ids_in_order.index(return_scene_id)
        if return_index <= entry_index:
            raise ValueError("The return scene must come after the diversion entry scene")

        diversion.return_scene_id = return_scene_id
