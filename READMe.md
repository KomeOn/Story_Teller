# Story Teller

Story Teller is a desktop-first prototype for writing and planning stories as
arcs, scenes, and diversions. The current UI starts with the canonical
`The Ashen City` sample project.

## Run the prototype

From the repository root, activate the project's Python environment and run:

```powershell
python main.py
```

The current UI displays the sample project in memory. It does not yet provide
Create/Open dialogs or save editor changes to a project file.

## Project files

Each project is stored in one SQLite database file with a `.storydb` extension.
For example: `Ashen City.storydb`. The file is a regular SQLite database; the
extension identifies it as a Story Teller project by convention.

Choose a location outside the source checkout, such as a `Story Teller`
directory in Documents. The application has no built-in default project
directory yet. `ProjectService` takes the path chosen by its caller; creating a
project refuses to overwrite an existing file, and opening a missing path
returns a not-found error rather than creating an empty database.

## Create, open, and save from Python

The application service coordinates database creation, validation, and
persistence. UI code can call this service without writing SQL or managing a
SQLite connection.

Create a project using the reusable sample data:

```python
from pathlib import Path

from samples.sample_project import create_sample_project
from services.project_service import ProjectService

project_path = Path.home() / "Documents" / "Story Teller" / "Ashen City.storydb"
project_path.parent.mkdir(parents=True, exist_ok=True)

service = ProjectService()
project = service.create(project_path, create_sample_project())
```

After changing the in-memory project, save the complete project snapshot to
the active database. Close the service when finished:

```python
try:
    service.save(project)
finally:
    service.close()
```

To open an existing project in a later session:

```python
from pathlib import Path

from services.project_service import ProjectService

project_path = Path.home() / "Documents" / "Story Teller" / "Ashen City.storydb"
service = ProjectService()
project = service.open(project_path)
try:
    # Use the loaded StoryProject in the application.
    print(project.project_name)
finally:
    service.close()
```

`open()` validates the database and reconstructs its stored project.
`save()` replaces the stored project snapshot transactionally, preserving the
previous snapshot if a save fails. A service instance keeps its active
connection open until `close()` is called or another project is successfully
activated.

## Back up and restore

There is no automatic backup or cloud synchronization yet. To make a manual
backup, close the service (or exit the app) first, then copy the complete
`.storydb` file to another location or backup device. Keep multiple dated
copies if you want a history of changes.

To restore a backup, copy it back to the desired project location and open
that copied `.storydb` file with `ProjectService.open()`. Do not copy a database
while Story Teller is writing to it.

## Current limitations

- The desktop UI displays the sample project in memory and is not yet connected
  to `ProjectService`; edits in the UI do not persist after closing it.
- Create/Open/Save are available through the Python service API, not UI dialogs.
- Cloud sync, collaboration, and automatic backups are not implemented.
- A database contains one project; each project uses its own `.storydb` file.
