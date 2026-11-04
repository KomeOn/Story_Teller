"""Tests for manuscript format exporters.

Run with ``python -m pytest tests/test_manuscript_export.py -q``.
"""

from docx import Document

from domain.models import StoryScene
from samples.sample_project import create_sample_project
from services.manuscript_export import export_docx, export_markdown


def test_docx_export_preserves_arc_order_and_content(tmp_path) -> None:
    """Export a manuscript with distinct arc sections and ordered scenes.

    Example: the main arc appears first, and its scene order follows the
    project's ``scene_ids_in_order`` even if the scenes list differs.
    """
    project = create_sample_project()
    path = export_docx(project, tmp_path / "nested" / "draft.docx")
    paragraphs = [paragraph.text for paragraph in Document(path).paragraphs]

    assert paragraphs[0] == project.project_name
    assert paragraphs.index("The departure") < paragraphs.index("The crossing") < paragraphs.index("The return")
    assert paragraphs.index("Mira's diversion") < paragraphs.index("Below the city")
    assert "Mira: Go." in paragraphs
    assert "The bells rang over the river." in paragraphs


def test_markdown_export_includes_unassigned_scenes_and_unicode(tmp_path) -> None:
    """Write UTF-8 Markdown and include scenes that are not assigned to arcs."""
    project = create_sample_project()
    project.project_name = "Tales of the Moon — 東京"
    project.scenes.append(
        StoryScene(
            scenes_id="unassigned-scene",
            scenes_name="Loose note — café",
            scenes_description="A note not yet assigned to an arc.",
        )
    )
    path = export_markdown(project, tmp_path / "nested" / "draft.md")
    text = path.read_text(encoding="utf-8")

    assert "# Tales of the Moon — 東京" in text
    assert "## Main story" in text
    assert text.index("### The departure") < text.index("### The crossing")
    assert "## Unassigned scenes" in text
    assert "### Loose note — café" in text
    assert "**Mira:** Go." in text
