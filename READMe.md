# Story Teller

<p align="center"><img src="assets/story-teller-logo.png" width="160" alt="Story Teller logo"></p>

Story Teller is a desktop-first writing and narrative-planning prototype. It
combines a scene outline, an integrated prose editor, and a graph view for a
main story and its parallel diversion arcs.

## Run the prototype

From the repository root, activate the project's Python environment and run:

```powershell
python main.py
```

## Build a portable Windows app

On Windows, install the project dependencies once, then build the self-contained
portable application folder:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
.\build-portable.ps1
```

Copy the resulting `dist\StoryTeller` folder to another Windows computer and
run `StoryTeller.exe`. Python does not need to be installed on the target
computer. Keep the whole folder together when moving it; it contains the Qt
runtime and the database schema. The app stores project files wherever you
choose to save them, so back up those `.storydb` files separately. The build
must be produced on Windows for Windows computers.

## Build a Windows installer

First build the portable folder above. Install Inno Setup from the
[official downloads page](https://jrsoftware.org/isdl.php), open
`installer.iss` in Inno Setup Compiler, and choose **Build > Compile**. The
installer will be written to `dist\installer`. This first installer targets
x64 Windows; Windows on Arm can run it through x64 emulation. A native ARM64
installer requires a separate ARM64 application build.

The application opens a blank **Untitled Story** with an empty Main story arc.
Use **File > New project** to start another blank story. To open the built-in
`The Ashen City` example, choose **Settings > Load example project now**. You
can also enable **Settings > Open example project on startup** to make the
example load at launch. Use the File menu to open or save SQLite `.storydb`
projects, import or export a native `.storyzip` project archive, and export a
manuscript as DOCX or Markdown.

## Project files

Each editable project is stored in one SQLite database file with a `.storydb`
extension. The native transfer format is a versioned ZIP archive with a
`.storyzip` extension and a `manifest.json` entry. The archive preserves
project structure and metadata; manuscript exports are intended for reading
and do not preserve all planning data.

Choose a project location outside the source checkout, such as a `Story Teller`
directory in Documents. The application does not choose a default project
directory. Creating a `.storydb` refuses to overwrite an existing file.

## Manuscript exports

Both DOCX and Markdown exports include the project title, description, arcs in
project order, and scenes in each arc's saved order. Each arc has its own
section so parallel arcs remain distinct. Unassigned scenes are included in a
separate section. Scene dialogue and prose are included; planning descriptions,
tags, character records, and graph relationships are preserved by the native
project archive instead.

Each selected scene has a **Read scene** view and an **Edit scene** view. The
reader shows only that scene. The short **Scene description** is its outline
summary and can be edited separately from **Opening action / prose**, the
narrative text. Add the remaining script lines in order. Choose a character
(or type a speaker name) for dialogue; use **Add action direction** to insert
an italicized stage direction between spoken lines. The read view follows the
selected scene and updates as you edit.

## Native project archives

Choose **File > Export project archive…** to create a `.storyzip` file. Choose
**File > Import project archive…** to load one into the application. Import
validates the format version and narrative references before replacing the
project shown in the window. The imported project is held in memory until you
use **Save As** to create a `.storydb` working copy.

The archive currently contains a version-1 JSON manifest. Import rejects
unknown versions and invalid references rather than silently dropping data.

## Create, open, and save from Python

The project service coordinates database creation, validation, and persistence
without requiring UI code to issue SQL:

```python
from pathlib import Path

from samples.sample_project import create_sample_project
from services.project_service import ProjectService

project_path = Path.home() / "Documents" / "Story Teller" / "Ashen City.storydb"
project_path.parent.mkdir(parents=True, exist_ok=True)

service = ProjectService()
project = service.create(project_path, create_sample_project())
try:
    project.scenes[0].scenes_prose = "A revised opening."
    service.save(project)
finally:
    service.close()
```

Open an existing project with `ProjectService.open(path)`. A service instance
keeps its SQLite connection open until `close()` is called or another project
is successfully activated.

## Back up and restore

There is no automatic backup or cloud synchronization. Export a `.storyzip`
archive for a portable copy of the complete narrative structure, or close the
application and copy the `.storydb` file for a database-level backup. To
restore an archive, import it and use Save As to create a working database.

## Current limitations

- Importing an archive replaces the project shown in the window; it does not
  merge projects.
- Archive format version 1 stores the project manifest and has no asset support.
- Manuscript exports keep each arc separate; they do not combine parallel arcs
  into a single chronological reading order.
- Cloud sync, collaboration, automatic backups, and third-party manuscript
  import are not implemented.
