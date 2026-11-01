-- Story Teller schema version 1.
-- Execute only when explicitly creating a new project database.
-- Enable PRAGMA foreign_keys = ON on every SQLite connection in Python too.

BEGIN IMMEDIATE;

CREATE TABLE story_projects (
    id          TEXT PRIMARY KEY NOT NULL,
    name        TEXT NOT NULL,
    description TEXT NOT NULL
);

CREATE TABLE characters (
    id         TEXT PRIMARY KEY NOT NULL,
    project_id TEXT NOT NULL,
    role       TEXT NOT NULL CHECK (role IN (
        'HERO', 'VILLAIN', 'SUPPORTING', 'NPC', 'ONE_OFF',
        'DLC_HERO', 'DLC_VILLAIN', 'DLC_SUPPORTING', 'DLC_NPC', 'DLC_ONE_OFF'
    )),
    name       TEXT NOT NULL,
    sex        TEXT NOT NULL,
    race       TEXT NOT NULL,
    UNIQUE (project_id, id),
    FOREIGN KEY (project_id) REFERENCES story_projects(id) ON DELETE CASCADE
);

CREATE TABLE story_scenes (
    id             TEXT PRIMARY KEY NOT NULL,
    project_id     TEXT NOT NULL,
    name           TEXT NOT NULL,
    description    TEXT NOT NULL,
    prose          TEXT NOT NULL DEFAULT '',
    dialogues_json TEXT NOT NULL DEFAULT '[]',
    UNIQUE (project_id, id),
    FOREIGN KEY (project_id) REFERENCES story_projects(id) ON DELETE CASCADE
);

CREATE TABLE story_arcs (
    id          TEXT PRIMARY KEY NOT NULL,
    project_id  TEXT NOT NULL,
    name        TEXT NOT NULL,
    description TEXT NOT NULL,
    type        TEXT NOT NULL CHECK (type IN ('MAIN', 'DIVERSION')),
    UNIQUE (project_id, id),
    FOREIGN KEY (project_id) REFERENCES story_projects(id) ON DELETE CASCADE
);

-- Arc ordering is independent. A scene may occur in more than one arc.
CREATE TABLE arc_scenes (
    project_id TEXT NOT NULL,
    arc_id     TEXT NOT NULL,
    scene_id   TEXT NOT NULL,
    position   INTEGER NOT NULL CHECK (position >= 0),
    PRIMARY KEY (arc_id, scene_id),
    UNIQUE (arc_id, position),
    FOREIGN KEY (project_id, arc_id)
        REFERENCES story_arcs(project_id, id) ON DELETE CASCADE,
    FOREIGN KEY (project_id, scene_id)
        REFERENCES story_scenes(project_id, id) ON DELETE CASCADE
);

CREATE TABLE tags (
    id         INTEGER PRIMARY KEY,
    project_id TEXT NOT NULL,
    name       TEXT NOT NULL,
    UNIQUE (project_id, id),
    UNIQUE (project_id, name),
    FOREIGN KEY (project_id) REFERENCES story_projects(id) ON DELETE CASCADE
);

CREATE TABLE project_tags (
    project_id TEXT NOT NULL,
    tag_id     INTEGER NOT NULL,
    PRIMARY KEY (project_id, tag_id),
    FOREIGN KEY (project_id) REFERENCES story_projects(id) ON DELETE CASCADE,
    FOREIGN KEY (project_id, tag_id)
        REFERENCES tags(project_id, id) ON DELETE CASCADE
);

CREATE TABLE arc_tags (
    project_id TEXT NOT NULL,
    arc_id     TEXT NOT NULL,
    tag_id     INTEGER NOT NULL,
    PRIMARY KEY (arc_id, tag_id),
    FOREIGN KEY (project_id, arc_id)
        REFERENCES story_arcs(project_id, id) ON DELETE CASCADE,
    FOREIGN KEY (project_id, tag_id)
        REFERENCES tags(project_id, id) ON DELETE CASCADE
);

CREATE TABLE scene_tags (
    project_id TEXT NOT NULL,
    scene_id   TEXT NOT NULL,
    tag_id     INTEGER NOT NULL,
    PRIMARY KEY (scene_id, tag_id),
    FOREIGN KEY (project_id, scene_id)
        REFERENCES story_scenes(project_id, id) ON DELETE CASCADE,
    FOREIGN KEY (project_id, tag_id)
        REFERENCES tags(project_id, id) ON DELETE CASCADE
);

CREATE TABLE scene_characters (
    project_id   TEXT NOT NULL,
    scene_id     TEXT NOT NULL,
    character_id TEXT NOT NULL,
    PRIMARY KEY (scene_id, character_id),
    FOREIGN KEY (project_id, scene_id)
        REFERENCES story_scenes(project_id, id) ON DELETE CASCADE,
    FOREIGN KEY (project_id, character_id)
        REFERENCES characters(project_id, id) ON DELETE CASCADE
);

CREATE TABLE arc_characters (
    project_id   TEXT NOT NULL,
    arc_id       TEXT NOT NULL,
    character_id TEXT NOT NULL,
    PRIMARY KEY (arc_id, character_id),
    FOREIGN KEY (project_id, arc_id)
        REFERENCES story_arcs(project_id, id) ON DELETE CASCADE,
    FOREIGN KEY (project_id, character_id)
        REFERENCES characters(project_id, id) ON DELETE CASCADE
);

CREATE TABLE diversion_links (
    id                TEXT PRIMARY KEY NOT NULL,
    project_id        TEXT NOT NULL,
    source_arc_id     TEXT NOT NULL,
    destination_arc_id TEXT NOT NULL,
    entry_scene_id    TEXT NOT NULL,
    return_scene_id   TEXT,
    notes             TEXT NOT NULL DEFAULT '',
    UNIQUE (project_id, destination_arc_id),
    FOREIGN KEY (project_id, source_arc_id)
        REFERENCES story_arcs(project_id, id) ON DELETE RESTRICT,
    FOREIGN KEY (project_id, destination_arc_id)
        REFERENCES story_arcs(project_id, id) ON DELETE RESTRICT,
    FOREIGN KEY (project_id, entry_scene_id)
        REFERENCES story_scenes(project_id, id) ON DELETE RESTRICT,
    FOREIGN KEY (project_id, return_scene_id)
        REFERENCES story_scenes(project_id, id) ON DELETE RESTRICT
);

CREATE TABLE story_edges (
    id               TEXT PRIMARY KEY NOT NULL,
    project_id       TEXT NOT NULL,
    source_scene_id  TEXT NOT NULL,
    target_scene_id  TEXT NOT NULL,
    type             TEXT NOT NULL CHECK (type IN ('REFERENCES')),
    FOREIGN KEY (project_id, source_scene_id)
        REFERENCES story_scenes(project_id, id) ON DELETE RESTRICT,
    FOREIGN KEY (project_id, target_scene_id)
        REFERENCES story_scenes(project_id, id) ON DELETE RESTRICT
);

CREATE INDEX idx_arc_scenes_scene ON arc_scenes(project_id, scene_id);
CREATE INDEX idx_scene_characters_character
    ON scene_characters(project_id, character_id);
CREATE INDEX idx_arc_characters_character
    ON arc_characters(project_id, character_id);
CREATE INDEX idx_story_edges_target ON story_edges(project_id, target_scene_id);

PRAGMA user_version = 1;
COMMIT;
