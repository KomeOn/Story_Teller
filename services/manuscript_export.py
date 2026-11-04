"""Export a project's arcs as readable manuscripts.

The exporters keep every arc in its own section. This preserves the ordering
within each parallel storyline without implying a single combined chronology.

Example::

    from pathlib import Path
    from samples.sample_project import create_sample_project
    from services.manuscript_export import export_docx, export_markdown

    project = create_sample_project()
    export_docx(project, Path("The Ashen City.docx"))
    export_markdown(project, Path("The Ashen City.md"))
"""

from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.shared import Inches

from domain.models import StoryArc, StoryProject, StoryScene


def _ordered_arcs(project: StoryProject) -> list[StoryArc]:
    """Return arcs in project order, including empty arcs."""
    return project.arcs


def _scenes_for_arc(project: StoryProject, arc: StoryArc) -> list[StoryScene]:
    """Resolve an arc's ordered scene IDs to the canonical scene objects."""
    by_id = {scene.scenes_id: scene for scene in project.scenes}
    return [by_id[scene_id] for scene_id in arc.scene_ids_in_order]


def export_docx(project: StoryProject, destination: str | Path) -> Path:
    """Write a DOCX manuscript and return its resolved destination.

    Each arc becomes a top-level section; scenes retain their arc order. Scene
    descriptions are planning metadata and are omitted. Dialogue is rendered
    as ``Speaker: text`` when a speaker is present.

    Example::

        output = export_docx(project, Path.home() / "Draft.docx")
        assert output.exists()
    """
    destination = Path(destination)
    document = Document()
    section = document.sections[0]
    section.left_margin = Inches(1)
    section.right_margin = Inches(1)
    document.add_heading(project.project_name, 0)
    if project.project_description:
        document.add_paragraph(project.project_description)

    assigned_ids: set[str] = set()
    for arc in _ordered_arcs(project):
        document.add_heading(arc.arcs_name, level=1)
        for scene in _scenes_for_arc(project, arc):
            assigned_ids.add(scene.scenes_id)
            document.add_heading(scene.scenes_name, level=2)
            _append_scene_docx(document, scene)

    unassigned = [scene for scene in project.scenes if scene.scenes_id not in assigned_ids]
    if unassigned:
        document.add_heading("Unassigned scenes", level=1)
        for scene in unassigned:
            document.add_heading(scene.scenes_name, level=2)
            _append_scene_docx(document, scene)

    destination.parent.mkdir(parents=True, exist_ok=True)
    document.save(destination)
    return destination


def _append_scene_docx(document: Document, scene: StoryScene) -> None:
    """Append dialogue and prose for one scene to a DOCX document."""
    for dialogue in scene.scenes_dialogues:
        speaker = dialogue.get("speaker", "").strip()
        text = dialogue.get("text", "")
        document.add_paragraph(f"{speaker}: {text}" if speaker else text)
    if scene.scenes_prose:
        for paragraph in scene.scenes_prose.splitlines():
            document.add_paragraph(paragraph)


def export_markdown(project: StoryProject, destination: str | Path) -> Path:
    """Write a Markdown manuscript with separate, ordered arc sections.

    Example::

        output = export_markdown(project, "Draft.md")
        print(output.read_text(encoding="utf-8"))
    """
    destination = Path(destination)
    lines = [f"# {project.project_name}"]
    if project.project_description:
        lines.extend(["", project.project_description])

    assigned_ids: set[str] = set()
    for arc in _ordered_arcs(project):
        lines.extend(["", f"## {arc.arcs_name}"])
        for scene in _scenes_for_arc(project, arc):
            assigned_ids.add(scene.scenes_id)
            _append_scene_markdown(lines, scene)

    unassigned = [scene for scene in project.scenes if scene.scenes_id not in assigned_ids]
    if unassigned:
        lines.extend(["", "## Unassigned scenes"])
        for scene in unassigned:
            _append_scene_markdown(lines, scene)

    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    return destination


def _append_scene_markdown(lines: list[str], scene: StoryScene) -> None:
    """Append one scene's title, dialogue, and prose to Markdown lines."""
    lines.extend(["", f"### {scene.scenes_name}"])
    for dialogue in scene.scenes_dialogues:
        speaker = dialogue.get("speaker", "").strip()
        text = dialogue.get("text", "")
        lines.extend(["", f"**{speaker}:** {text}" if speaker else text])
    if scene.scenes_prose:
        lines.extend(["", scene.scenes_prose])
