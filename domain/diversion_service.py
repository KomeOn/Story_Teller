"""Application-independent operations for story arcs and diversion links.

Arc scene order is stored in ``StoryArc.scene_ids_in_order``. Diversion entry
and return anchors are stored in ``StoryProject.diversion_links``; this module
does not create duplicate graph edges for those relationships.
"""

from __future__ import annotations

from uuid import uuid4

from .models import ArcType, DiversionLink, StoryArc, StoryProject, StoryScene


class Diversion:
    """Create and edit story arcs and their diversion links.

    The service mutates the supplied ``StoryProject`` in memory. It does not
    load or save projects, and it does not depend on the UI.

    Example:
        diversion = service.create_diversion(
            name="Mira's detour", entry_scene_id="main-scene-b"
        )
        service.add_scene_to_arc(
            arc_id=diversion.arcs_id,
            scene=under_city_scene,
            after_scene_id=None,  # None appends the scene to the arc.
        )
        service.set_return_point(
            diversion_arc_id=diversion.arcs_id,
            return_scene_id="main-scene-d",
        )

    In this example, ``name`` is the new diversion arc's title,
    ``entry_scene_id`` identifies a scene in the main arc, ``arc_id`` selects
    the arc receiving the new scene, and ``return_scene_id`` selects a later
    scene in the main arc. ``service`` and ``under_city_scene`` are objects
    created by the caller.
    """

    def __init__(self, project: StoryProject) -> None:
        """Create a service that operates on an existing project.

        Args:
            project: The project whose arcs, scenes, and diversion links this
                service will read and update.
        """
        self.project_pointer = project

    def __find_arc(self, arc_id: str) -> StoryArc:
        """Return the project arc with ``arc_id``.

        Args:
            arc_id: Stable ID of the arc to find.

        Raises:
            ValueError: If no project arc has that ID.
        """
        for arc in self.project_pointer.arcs:
            if arc.arcs_id == arc_id:
                return arc
        raise ValueError(f"Arc not found: {arc_id}")

    def __find_scene(self, scene_id: str) -> StoryScene:
        """Return the project scene with ``scene_id``.

        Args:
            scene_id: Stable ID of the scene to find.

        Raises:
            ValueError: If no project scene has that ID.
        """
        for scene in self.project_pointer.scenes:
            if scene.scenes_id == scene_id:
                return scene
        raise ValueError(f"Scene not found: {scene_id}")

    def __main_arc(self) -> StoryArc:
        """Return the project's single main arc.

        Raises:
            ValueError: If the project has zero or multiple main arcs.
        """
        main_arcs = [arc for arc in self.project_pointer.arcs if arc.arc_type is ArcType.MAIN]
        if len(main_arcs) != 1:
            raise ValueError(f"Expected exactly one main arc; found {len(main_arcs)}")
        return main_arcs[0]

    def __diversion_link(self, diversion_arc_id: str) -> DiversionLink:
        """Return the unique link whose destination is the given diversion.

        Args:
            diversion_arc_id: Stable ID of the destination diversion arc.

        Raises:
            ValueError: If the diversion has no link or has multiple links.
        """
        links = [
            link
            for link in self.project_pointer.diversion_links
            if link.destination_arc_id == diversion_arc_id
        ]
        if len(links) != 1:
            raise ValueError(
                f"Expected exactly one link for diversion {diversion_arc_id}; found {len(links)}"
            )
        return links[0]

    def __make_diversion_link(
        self,
        source_arc: StoryArc,
        destination_arc: StoryArc,
        entry_scene_id: str,
        notes: str = "",
    ) -> DiversionLink:
        """Build a validated link without adding it to the project.

        Args:
            source_arc: The project's main arc.
            destination_arc: The diversion arc receiving the link.
            entry_scene_id: ID of a scene in ``source_arc`` where the
                diversion branches off.
            notes: Optional explanatory text for the relationship.

        Returns:
            A new link with a generated stable ID.

        Raises:
            ValueError: If the arc types, entry scene, or existing links
                violate the one-main-to-one-diversion MVP rules.
        """
        main_arc = self.__main_arc()
        if source_arc.arcs_id != main_arc.arcs_id:
            raise ValueError("The source arc must be the project's main arc")
        if destination_arc.arc_type is not ArcType.DIVERSION:
            raise ValueError("The destination arc must be a diversion")
        self.__find_scene(entry_scene_id)
        if entry_scene_id not in source_arc.scene_ids_in_order:
            raise ValueError("The entry scene must belong to the source main arc")
        if any(
            link.destination_arc_id == destination_arc.arcs_id
            for link in self.project_pointer.diversion_links
        ):
            raise ValueError("This diversion already has a link")

        return DiversionLink(
            link_id=str(uuid4()),
            source_arc_id=source_arc.arcs_id,
            destination_arc_id=destination_arc.arcs_id,
            entry_scene_id=entry_scene_id,
            notes=notes,
        )

    def create_diversion(self, name: str, entry_scene_id: str) -> StoryArc:
        """Create an empty diversion arc and link it to the main arc.

        Args:
            name: Title for the new diversion arc.
            entry_scene_id: ID of a scene in the main arc where the diversion
                begins.

        Returns:
            The newly created diversion arc. Its scene order starts empty.

        Raises:
            ValueError: If the name is blank, the project does not have exactly
                one main arc, or the entry scene is missing or outside it.
        """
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
        )
        link = self.__make_diversion_link(main_arc, diversion, entry_scene_id)

        # Both records are fully validated before either project collection changes.
        self.project_pointer.arcs.append(diversion)
        self.project_pointer.diversion_links.append(link)
        return diversion

    def form_diversion_link(
        self,
        source_arc_id: str,
        diversion_arc_id: str,
        entry_scene_id: str,
        notes: str = "",
    ) -> DiversionLink:
        """Link existing main and diversion arcs at a main-arc entry scene.

        Args:
            source_arc_id: ID of the project's main arc.
            diversion_arc_id: ID of an existing diversion arc.
            entry_scene_id: ID of a scene in the main arc where the diversion
                begins.
            notes: Optional explanatory text for the relationship.

        Returns:
            The newly created diversion link.

        Raises:
            ValueError: If an arc or scene is missing, the arcs have the wrong
                types, the entry scene is outside the main arc, or the
                diversion already has a link.
        """
        source_arc = self.__find_arc(source_arc_id)
        destination_arc = self.__find_arc(diversion_arc_id)
        link = self.__make_diversion_link(
            source_arc, destination_arc, entry_scene_id, notes
        )
        self.project_pointer.diversion_links.append(link)
        return link

    def add_scene_to_arc(
        self,
        arc_id: str,
        scene: StoryScene,
        after_scene_id: str | None = None,
    ) -> None:
        """Add a new scene record to an arc, at the end or after an anchor.

        The scene is stored once in ``project.scenes``; its ID is inserted into
        only the selected arc's ordered scene list.

        Args:
            arc_id: ID of the arc that will contain the scene.
            scene: New scene record. Its ID must not already exist in the
                project.
            after_scene_id: Existing scene ID in this arc after which to
                insert the new scene. ``None`` appends it to the end.

        Raises:
            ValueError: If the arc does not exist, the scene ID is already
                used, or the insertion anchor is not in the selected arc.
        """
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

        self.project_pointer.scenes.append(scene)
        arc.scene_ids_in_order.insert(insert_at, scene.scenes_id)

    def assign_existing_scene_to_arc(self, arc_id: str, scene_id: str) -> None:
        """Assign an existing unassigned scene to an arc without duplicating it."""
        arc = self.__find_arc(arc_id)
        self.__find_scene(scene_id)
        if any(scene_id in item.scene_ids_in_order for item in self.project_pointer.arcs):
            raise ValueError("The scene is already assigned to an arc")
        arc.scene_ids_in_order.append(scene_id)

    def move_scene_between_arcs(
        self, source_arc_id: str, destination_arc_id: str, scene_id: str
    ) -> None:
        """Move a scene between arcs while preserving its project record."""
        source = self.__find_arc(source_arc_id)
        destination = self.__find_arc(destination_arc_id)
        self.__find_scene(scene_id)
        if source.arcs_id == destination.arcs_id:
            raise ValueError("Choose a different destination arc")
        if source.scene_ids_in_order.count(scene_id) != 1:
            raise ValueError("The scene must occur exactly once in its source arc")
        if scene_id in destination.scene_ids_in_order:
            raise ValueError("The scene is already in the destination arc")
        if source.arc_type is ArcType.MAIN and any(
            link.entry_scene_id == scene_id or link.return_scene_id == scene_id
            for link in self.project_pointer.diversion_links
        ):
            raise ValueError("A scene anchoring a diversion link cannot leave the main arc")

        source.scene_ids_in_order.remove(scene_id)
        destination.scene_ids_in_order.append(scene_id)

    def add_scene_to_diversion(
        self,
        diversion_arc_id: str,
        scene: StoryScene,
        after_scene_id: str | None = None,
    ) -> None:
        """Add a scene specifically to a diversion arc.

        This convenience method verifies the target arc is a diversion, then
        uses :meth:`add_scene_to_arc` to store the scene and update only that
        diversion's order.

        Args:
            diversion_arc_id: ID of the diversion arc receiving the scene.
            scene: New scene record with a project-unique ID.
            after_scene_id: Existing scene in the diversion after which to
                insert the new scene. ``None`` appends it.

        Raises:
            ValueError: If the target is not a diversion or the scene or
                insertion anchor is invalid.
        """
        diversion = self.__find_arc(diversion_arc_id)
        if diversion.arc_type is not ArcType.DIVERSION:
            raise ValueError("Scenes can only be added here to a diversion arc")

        self.add_scene_to_arc(
            arc_id=diversion_arc_id,
            scene=scene,
            after_scene_id=after_scene_id,
        )

    def find_scene_references(
        self, scene_id: str, excluding_arc_id: str | None = None
    ) -> list[str]:
        """Describe current arc, edge, and diversion-link references to a scene.

        Args:
            scene_id: ID of the scene whose references should be found.
            excluding_arc_id: Optional arc ID whose membership should be
                omitted. This is useful when checking whether a scene can be
                deleted from its owning arc.

        Returns:
            Human-readable descriptions of each remaining reference. An empty
            list means no references were found in those project structures.

        Raises:
            ValueError: If the scene does not exist in the project.
        """
        self.__find_scene(scene_id)
        references: list[str] = []

        for arc in self.project_pointer.arcs:
            if arc.arcs_id != excluding_arc_id and scene_id in arc.scene_ids_in_order:
                references.append(f"arc '{arc.arcs_name}' ({arc.arcs_id}) scene order")

        for edge in self.project_pointer.edges:
            if edge.edge_from == scene_id:
                references.append(f"edge '{edge.edge_id}' source")
            if edge.edge_to == scene_id:
                references.append(f"edge '{edge.edge_id}' destination")

        for link in self.project_pointer.diversion_links:
            if link.entry_scene_id == scene_id:
                references.append(f"diversion link '{link.link_id}' entry scene")
            if link.return_scene_id == scene_id:
                references.append(f"diversion link '{link.link_id}' return scene")

        return references

    def delete_scene_from_arc(self, arc_id: str, scene_id: str) -> StoryScene:
        """Delete a scene from one arc and remove its project record.

        The scene must belong to the selected arc and have no other arc,
        scene-edge, or diversion-link references. Deleting a diversion scene
        does not change that diversion's entry or return anchors, which refer
        to main-arc scenes.

        Args:
            arc_id: ID of the arc from which the scene will be deleted.
            scene_id: ID of the scene to delete.

        Returns:
            The deleted scene record.

        Raises:
            ValueError: If the arc or scene is missing, the scene is not in the
                selected arc, the project contains duplicate scene records,
                or another project structure still refers to the scene.
        """
        arc = self.__find_arc(arc_id)
        scene = self.__find_scene(scene_id)
        if scene_id not in arc.scene_ids_in_order:
            raise ValueError("The scene must belong to the selected arc")

        scene_records = [item for item in self.project_pointer.scenes if item.scenes_id == scene_id]
        if len(scene_records) != 1:
            raise ValueError(f"Expected exactly one project record for scene {scene_id}")

        references = self.find_scene_references(scene_id, excluding_arc_id=arc_id)
        if references:
            raise ValueError(
                f"Cannot delete scene {scene_id}; it is still referenced by: "
                + ", ".join(references)
            )

        if arc.scene_ids_in_order.count(scene_id) != 1:
            raise ValueError(f"Expected scene {scene_id} to occur once in the selected arc")

        arc.scene_ids_in_order.remove(scene_id)
        self.project_pointer.scenes.remove(scene)
        return scene

    def reorder_scenes(self, arc_id: str, scene_id: str, new_index: int) -> None:
        """Move a scene to a zero-based position within one arc.

        The operation changes only the selected arc's order. Reordering the
        main arc is rejected if it would put a diversion's return at or before
        its entry point.

        Args:
            arc_id: ID of the arc whose order is being changed.
            scene_id: ID of a scene already in that arc.
            new_index: Its final zero-based index in the ordered scene list.

        Raises:
            ValueError: If the arc or scene is missing, the index is invalid,
                or the change would invalidate a diversion link.
        """
        arc = self.__find_arc(arc_id)
        if scene_id not in arc.scene_ids_in_order:
            raise ValueError("The scene must belong to the target arc")
        if not 0 <= new_index < len(arc.scene_ids_in_order):
            raise ValueError("new_index is outside the arc's scene order")

        reordered_ids = list(arc.scene_ids_in_order)
        reordered_ids.remove(scene_id)
        reordered_ids.insert(new_index, scene_id)

        for link in self.project_pointer.diversion_links:
            if link.source_arc_id != arc_id or link.return_scene_id is None:
                continue
            if link.entry_scene_id not in reordered_ids or link.return_scene_id not in reordered_ids:
                raise ValueError("The diversion link references a scene missing from the main arc")
            if reordered_ids.index(link.return_scene_id) <= reordered_ids.index(link.entry_scene_id):
                raise ValueError("Reordering would place a return scene before its entry scene")

        arc.scene_ids_in_order[:] = reordered_ids

    def set_return_point(
        self, diversion_arc_id: str, return_scene_id: str | None
    ) -> None:
        """Set or clear the main-arc scene where a diversion reconnects.

        Args:
            diversion_arc_id: ID of the diversion whose link is being edited.
            return_scene_id: ID of a later scene in the link's main arc, or
                ``None`` to clear the optional return point.

        Raises:
            ValueError: If the target is not a linked diversion, the scene is
                missing or outside the main arc, or it is not after the entry
                scene in main-arc order.
        """
        diversion = self.__find_arc(diversion_arc_id)
        if diversion.arc_type is not ArcType.DIVERSION:
            raise ValueError("A return point can only be set on a diversion arc")
        link = self.__diversion_link(diversion_arc_id)

        if return_scene_id is None:
            link.return_scene_id = None
            return

        main_arc = self.__find_arc(link.source_arc_id)
        if main_arc.arc_type is not ArcType.MAIN:
            raise ValueError("A diversion link must originate from the main arc")
        self.__find_scene(return_scene_id)
        if return_scene_id not in main_arc.scene_ids_in_order:
            raise ValueError("The return scene must belong to the main arc")
        if link.entry_scene_id not in main_arc.scene_ids_in_order:
            raise ValueError("The diversion link must have a valid main-arc entry scene")

        entry_index = main_arc.scene_ids_in_order.index(link.entry_scene_id)
        return_index = main_arc.scene_ids_in_order.index(return_scene_id)
        if return_index <= entry_index:
            raise ValueError("The return scene must come after the diversion entry scene")

        link.return_scene_id = return_scene_id
