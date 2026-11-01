# SQLite Storage Design

This document defines the initial local SQLite format for the `StoryProject` domain model in `domain/models.py`. It is a design contract for Milestone 2; it does not require a network service or cloud account.

## Design goals

- Store one project and all of its narrative data in one SQLite database file.
- Preserve the domain model's stable IDs, prose, associations, and relationships.
- Store scene ordering separately for each arc.
- Keep sequence membership, diversion links, and explicit scene references as distinct concepts.
- Reject invalid or unsupported project databases without silently dropping data.

## Project database files

The user chooses where to create or save a project database. Use a `.storydb` extension by default (for example, `Ashen City.storydb`); the extension is a convention and the file remains an ordinary SQLite database. Opening an existing path must not create an empty database if the file is missing. Creating a project and opening an existing project are separate operations.

The application should show the chosen path as the project's location. Do not place user project data inside the source checkout or silently move it into an application cache. Backup and cloud synchronization are outside this milestone; users should be able to copy a closed database file as a backup.

## ID and ownership rules

- Persist the IDs already present on domain objects as `TEXT PRIMARY KEY` values. Do not derive IDs from project, arc, or scene names; names can be edited and are not identity.
- Every project-owned row stores `project_id` as a foreign key to `story_projects.id`.
- IDs are unique within the whole database. Arc and scene IDs are not regenerated when their names change.
- Foreign keys must be enabled on every SQLite connection with `PRAGMA foreign_keys = ON`.

## Tables

Use lowercase `snake_case` table and column names. Use explicit names for relationship endpoints; avoid SQL keywords such as `FROM` and `TO` as column names.

### `story_projects`

One row per database/project.

| Column | Storage | Domain field |
| --- | --- | --- |
| `id` | `TEXT PRIMARY KEY` | `project_id` |
| `name` | `TEXT NOT NULL` | `project_name` |
| `description` | `TEXT NOT NULL` | `project_description` |

Project tags are stored through `tags` and `project_tags`, not as a list column.

### `characters`

| Column | Storage | Domain field |
| --- | --- | --- |
| `id` | `TEXT PRIMARY KEY` | `character_id` |
| `project_id` | `TEXT NOT NULL` FK | Owning project |
| `role` | `TEXT NOT NULL` | `character_role` enum name |
| `name` | `TEXT NOT NULL` | `attributes.name` |
| `sex` | `TEXT NOT NULL` | `attributes.sex` |
| `race` | `TEXT NOT NULL` | `attributes.race` |

### `story_scenes`

| Column | Storage | Domain field |
| --- | --- | --- |
| `id` | `TEXT PRIMARY KEY` | `scenes_id` |
| `project_id` | `TEXT NOT NULL` FK | Owning project |
| `name` | `TEXT NOT NULL` | `scenes_name` |
| `description` | `TEXT NOT NULL` | `scenes_description` |
| `prose` | `TEXT NOT NULL DEFAULT ''` | `scenes_prose` |
| `dialogues_json` | `TEXT NOT NULL DEFAULT '[]'` | `scenes_dialogues` |

`dialogues_json` stores a JSON array of objects, matching the current `List[Dict[str, str]]` model. Validate that the top-level value is an array and each entry is an object with string keys and string values when saving and loading. This avoids inventing a dialogue schema before the domain model defines one.

### `story_arcs`

| Column | Storage | Domain field |
| --- | --- | --- |
| `id` | `TEXT PRIMARY KEY` | `arcs_id` |
| `project_id` | `TEXT NOT NULL` FK | Owning project |
| `name` | `TEXT NOT NULL` | `arcs_name` |
| `description` | `TEXT NOT NULL` | `arcs_description` |
| `type` | `TEXT NOT NULL` | `arc_type` enum name (`MAIN`, `DIVERSION`) |

### `arc_scenes`

Stores membership and ordering, instead of a list of scene IDs in `story_arcs`.

| Column | Storage | Meaning |
| --- | --- | --- |
| `project_id` | `TEXT NOT NULL` FK | Owning project |
| `arc_id` | `TEXT NOT NULL` FK | Member arc |
| `scene_id` | `TEXT NOT NULL` FK | Member scene |
| `position` | `INTEGER NOT NULL CHECK (position >= 0)` | Zero-based order within this arc |

Use a primary key on `(arc_id, scene_id)` and a unique constraint on `(arc_id, position)`. A scene may be represented in more than one arc unless a domain rule later forbids that; each arc's ordering remains independent.

### `tags`, `project_tags`, `arc_tags`, and `scene_tags`

Tags are plain strings in the current model and have no separate metadata. Store them in a per-project `tags` table with a stable integer primary key and `UNIQUE(project_id, name)`. Assignment tables connect a tag to its owner:

- `project_tags(project_id, tag_id)`
- `arc_tags(project_id, arc_id, tag_id)`
- `scene_tags(project_id, scene_id, tag_id)`

Each assignment has a composite primary key over its owner and `tag_id`, with foreign keys to both the owner and tag. On load, return the tag names in a deterministic order (alphabetically) because the domain fields are lists but do not currently define a meaningful tag order.

### `scene_characters` and `arc_characters`

These junction tables persist `StoryScene.character_ids` and `StoryArc.character_ids`. Each stores `project_id`, its owner ID (`scene_id` or `arc_id`), and `character_id`, with a composite primary key over owner and character. Keep character associations separate from physical presence or absence in the prose.

### `diversion_links`

| Column | Storage | Domain field |
| --- | --- | --- |
| `id` | `TEXT PRIMARY KEY` | `link_id` |
| `project_id` | `TEXT NOT NULL` FK | Owning project |
| `source_arc_id` | `TEXT NOT NULL` FK | `source_arc_id` |
| `destination_arc_id` | `TEXT NOT NULL` FK | `destination_arc_id` |
| `entry_scene_id` | `TEXT NOT NULL` FK | `entry_scene_id` in the main arc |
| `return_scene_id` | `TEXT NULL` FK | Optional later scene in the main arc |
| `notes` | `TEXT NOT NULL DEFAULT ''` | `notes` |

Add `UNIQUE(project_id, destination_arc_id)` so an MVP diversion has at most one entry link. The return point is nullable and does not control whether the diversion or its scenes exist. Validate arc types, scene membership, and that the return scene follows the entry scene in the main arc in the domain/application layer; a simple foreign key cannot enforce these rules.

### `story_edges`

| Column | Storage | Domain field |
| --- | --- | --- |
| `id` | `TEXT PRIMARY KEY` | `edge_id` |
| `project_id` | `TEXT NOT NULL` FK | Owning project |
| `source_scene_id` | `TEXT NOT NULL` FK | `edge_from` |
| `target_scene_id` | `TEXT NOT NULL` FK | `edge_to` |
| `type` | `TEXT NOT NULL` | `edge_type` enum name (`REFERENCES`) |

These are explicit relationships only. Arc sequence is represented by `arc_scenes`; diversion entry and return anchors are represented by `diversion_links`. Do not duplicate those relationships as `story_edges`.

## Referential integrity and deletion

Use foreign keys for all project-owned records and associations. Enable foreign keys for every connection and use transactions for project saves. Deleting a project may cascade to all of its owned rows. Deleting an arc or scene that is referenced by a diversion link or explicit story edge should be rejected by foreign keys unless the application has first applied a domain-approved unlink or delete operation. Never silently remove references or prose.

Use composite foreign keys where practical to ensure a junction row cannot connect records belonging to different projects. The database layer must also validate the loaded project as a whole, including domain rules that SQL constraints cannot express.

## Schema versioning

Use SQLite's `PRAGMA user_version` as the schema version. A newly created database starts at version `1`. The application has a supported schema version constant; every later schema change adds a numbered, forward-only migration (for example, migration 1 to 2) and updates `user_version` only after the migration succeeds.

On open:

1. Read `user_version` before running application queries or changing the file.
2. If the version is `0` and the file is empty/new, initialize the current schema as a project-creation operation. If a non-empty database has version `0`, treat it as unversioned/unsupported and do not guess its format.
3. If the version is lower than the application's supported version, apply each required migration in order, inside a transaction. Create a pre-migration backup first. Commit the schema changes and new `user_version` together.
4. If a migration fails, roll back the transaction, retain the original database and backup, and report the migration/version and error. Do not open it for writes.
5. If the version is higher than the application's supported version, do not migrate, alter, or open it for writes. Report that a newer application version is needed. Read-only inspection may be offered later, but is not required for this milestone.

Migration scripts should be deterministic, checked into source control, and never rewrite user data without a defined transformation. Milestone 2 needs the version-1 schema and the migration runner structure; it does not need speculative migrations for tables that do not exist yet.

## Missing, malformed, and unsupported databases

- **Missing path:** Opening an existing project path that does not exist returns a clear not-found error. Only an explicit create-project action creates a database. Do not silently create an empty file during open.
- **Malformed or unreadable file:** If SQLite cannot open the file, required tables or columns are missing, JSON fields are invalid, or `PRAGMA integrity_check` fails, report a clear corruption/format error. Preserve the original file, do not overwrite it, and do not attempt automatic repair. Offer recovery from a user backup in a later UI milestone.
- **Newer schema version:** Refuse writes and migration with a message that the project was created by a newer application. Preserve the file unchanged.
- **Older schema version:** Back up, migrate transactionally, then open only if all migrations and post-migration validation succeed.
- **Invalid narrative references:** Reject loading with diagnostics identifying the invalid record/reference. Do not discard invalid links, tags, scenes, or prose to make loading appear successful.

Database errors should be converted into storage-layer exceptions with actionable messages while retaining the original exception for diagnostics. UI dialogs and recovery flows are outside this storage design.

## Save and load behavior

- Save the complete project in one transaction so a failed save cannot leave a partially written project.
- Preserve all IDs and all prose exactly.
- Load arc scene IDs by `position ASC`.
- Load each enum by its stored enum name; unknown values are unsupported data and must produce an error rather than a silent fallback.
- Validate JSON dialogue data, references, and domain invariants after reconstruction.
- Return the existing domain dataclasses; storage code must not make SQL or SQLite types part of `domain/`.

## Proposed code locations

- `storage/database.py`: connect, enable foreign keys, initialize schema, read schema version, and run migrations.
- `storage/repositories.py`: save and load `StoryProject` data using transactions.
- `storage/migrations/`: numbered migration modules or SQL files, beginning with the initial schema migration.
- `services/project_service.py`: application-level create/open/save operations that use a repository without exposing SQL to the UI.
- `tests/test_database.py`: initialization, version handling, and migration behavior.
- `tests/test_persistence.py`: project round trips, integrity checks, and invalid data behavior.

These files are design locations; this document does not imply they already exist.
