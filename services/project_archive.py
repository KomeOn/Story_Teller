"""Read and write versioned Story Teller project archives.

Archives are ZIP files containing ``manifest.json``. The JSON payload stores
the complete domain project, including arc order and diversion relationships.
The SQLite ``.storydb`` format remains the editable working-project format.

Example::

    from pathlib import Path
    from samples.sample_project import create_sample_project
    from services.project_archive import export_project_archive, import_project_archive

    path = export_project_archive(create_sample_project(), Path("backup.storyzip"))
    restored = import_project_archive(path)
"""

from __future__ import annotations

import json
import zipfile
from dataclasses import asdict
from enum import Enum
from pathlib import Path
from typing import Any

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
from storage.repositories import ProjectRepository

FORMAT_NAME = "story-teller-project"
FORMAT_VERSION = 1
MANIFEST_NAME = "manifest.json"


class ProjectArchiveError(ValueError):
    """Raised when a project archive is malformed or unsupported."""


def _json_value(value: Any) -> Any:
    """Convert dataclasses and enums to JSON-compatible values."""
    if isinstance(value, Enum):
        return value.name
    if isinstance(value, list):
        return [_json_value(item) for item in value]
    if isinstance(value, dict):
        return {key: _json_value(item) for key, item in value.items()}
    if hasattr(value, "__dataclass_fields__"):
        return {key: _json_value(item) for key, item in asdict(value).items()}
    return value


def export_project_archive(project: StoryProject, destination: str | Path) -> Path:
    """Write a versioned ZIP archive and return its resolved path.

    The project is validated before writing. The destination is replaced only
    after a complete temporary archive has been built.

    Example::

        archive = export_project_archive(project, "backup.storyzip")
        assert archive.suffix == ".storyzip"
    """
    ProjectRepository.validate_project(project)
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    manifest = {
        "format": FORMAT_NAME,
        "format_version": FORMAT_VERSION,
        "project": _json_value(project),
    }
    # Write to a sibling temporary file so a failure cannot leave a partial
    # archive at the chosen destination.
    temporary = destination.with_name(destination.name + ".tmp")
    try:
        with zipfile.ZipFile(temporary, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr(MANIFEST_NAME, json.dumps(manifest, ensure_ascii=False, indent=2))
        temporary.replace(destination)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise
    return destination


def import_project_archive(source: str | Path) -> StoryProject:
    """Read, reconstruct, and validate a project from a native ZIP archive.

    Unknown format versions are rejected. Import returns a new in-memory
    project and does not alter a database or an active project.

    Example::

        imported = import_project_archive("backup.storyzip")
        print(imported.project_name)
    """
    source = Path(source)
    try:
        with zipfile.ZipFile(source, "r") as archive:
            names = archive.namelist()
            if names.count(MANIFEST_NAME) != 1:
                raise ProjectArchiveError("Archive must contain exactly one manifest.json")
            if any(Path(name).is_absolute() or ".." in Path(name).parts for name in names):
                raise ProjectArchiveError("Archive contains an unsafe path")
            manifest = json.loads(archive.read(MANIFEST_NAME).decode("utf-8"))
    except ProjectArchiveError:
        raise
    except (OSError, zipfile.BadZipFile, KeyError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ProjectArchiveError(f"Could not read project archive: {error}") from error

    if not isinstance(manifest, dict) or manifest.get("format") != FORMAT_NAME:
        raise ProjectArchiveError("File is not a Story Teller project archive")
    version = manifest.get("format_version")
    if type(version) is not int or version != FORMAT_VERSION:
        raise ProjectArchiveError(
            f"Unsupported project archive version: {version!r}"
        )
    try:
        project = _project_from_json(manifest["project"])
        ProjectRepository.validate_project(project)
    except ProjectArchiveError:
        raise
    except (KeyError, TypeError, ValueError) as error:
        raise ProjectArchiveError(f"Invalid project data in archive: {error}") from error
    return project


def _project_from_json(data: dict[str, Any]) -> StoryProject:
    """Rebuild domain dataclasses while rejecting unknown enum names."""
    characters = [
        Character(
            character_id=item["character_id"],
            character_role=CharacterRole[item["character_role"]],
            attributes=CharacterAttributes(**item["attributes"]),
        )
        for item in data["characters"]
    ]
    scenes = [StoryScene(**item) for item in data["scenes"]]
    arcs = [
        StoryArc(**{**item, "arc_type": ArcType[item["arc_type"]]})
        for item in data["arcs"]
    ]
    diversions = [DiversionLink(**item) for item in data["diversion_links"]]
    edges = [
        StoryEdge(**{**item, "edge_type": EdgeType[item["edge_type"]]})
        for item in data["edges"]
    ]
    return StoryProject(
        project_id=data["project_id"],
        project_name=data["project_name"],
        project_description=data["project_description"],
        characters=characters,
        project_tags=data["project_tags"],
        scenes=scenes,
        arcs=arcs,
        diversion_links=diversions,
        edges=edges,
    )
