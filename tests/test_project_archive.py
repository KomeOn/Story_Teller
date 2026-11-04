"""Tests for native project archive import/export.

Run with ``python -m pytest tests/test_project_archive.py -q``.
"""

import json
import zipfile

import pytest

from samples.sample_project import create_sample_project
from services.project_archive import (
    FORMAT_NAME,
    MANIFEST_NAME,
    ProjectArchiveError,
    export_project_archive,
    import_project_archive,
)


def test_archive_round_trip_preserves_entire_project(tmp_path) -> None:
    """Round-trip the sample project including all parallel narrative data."""
    project = create_sample_project()
    path = export_project_archive(project, tmp_path / "nested" / "backup.storyzip")

    assert path.exists()
    assert import_project_archive(path) == project


def test_archive_export_rejects_invalid_project_without_partial_file(tmp_path) -> None:
    """Invalid relationships fail validation before an archive is produced."""
    project = create_sample_project()
    project.diversion_links[0].return_scene_id = "missing-scene"
    path = tmp_path / "bad.storyzip"

    with pytest.raises(ValueError, match="unknown return scene"):
        export_project_archive(project, path)
    assert not path.exists()


def test_archive_import_rejects_unsupported_format_version(tmp_path) -> None:
    """A future manifest version is reported without guessing its schema."""
    path = tmp_path / "future.storyzip"
    manifest = {"format": FORMAT_NAME, "format_version": 999, "project": {}}
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr(MANIFEST_NAME, json.dumps(manifest))

    with pytest.raises(ProjectArchiveError, match="Unsupported project archive version"):
        import_project_archive(path)


def test_archive_import_rejects_malformed_zip(tmp_path) -> None:
    """Corrupt or non-ZIP files return a useful archive error."""
    path = tmp_path / "broken.storyzip"
    path.write_text("not a ZIP archive", encoding="utf-8")

    with pytest.raises(ProjectArchiveError, match="Could not read project archive"):
        import_project_archive(path)


def test_archive_import_rejects_invalid_references(tmp_path) -> None:
    """Broken graph references surface as archive errors rather than data loss."""
    project = create_sample_project()
    # Build a structurally valid archive payload directly to exercise import
    # validation independently of the export preflight check.
    path = tmp_path / "invalid.storyzip"
    export_project_archive(project, path)
    with zipfile.ZipFile(path) as source:
        manifest = json.loads(source.read(MANIFEST_NAME))
    manifest["project"]["edges"][0]["edge_to"] = "missing-scene"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr(MANIFEST_NAME, json.dumps(manifest))

    with pytest.raises(ProjectArchiveError, match="unknown target scene"):
        import_project_archive(path)


def test_archive_import_rejects_unsafe_member_paths(tmp_path) -> None:
    """Reject ZIP paths that could escape the archive's project directory."""
    path = tmp_path / "unsafe.storyzip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr(MANIFEST_NAME, "{}")
        archive.writestr("../outside.txt", "ignored")

    with pytest.raises(ProjectArchiveError, match="unsafe path"):
        import_project_archive(path)
