"""Application-level create, open, save, and close operations for projects.

UI code can use :class:`ProjectService` without importing SQLite or managing
database connections. A service instance owns at most one active project
connection; call :meth:`close` when that project is no longer in use.
"""

from pathlib import Path

import sqlite3

from domain.models import StoryProject
from storage.database import DBConnection
from storage.repositories import ProjectRepository


class ProjectService:
    """Coordinate a project's database lifecycle and repository operations.

    Example::

        service = ProjectService()
        project = service.create("stories/ashen-city.storydb", new_project)
        # The UI edits ``project`` and then requests a save.
        service.save(project)
        service.close()

    ``create`` refuses an existing database path through ``DBConnection``;
    ``open`` validates the file and reconstructs its sole stored project.
    The service owns the active connection until another project is activated
    or ``close`` is called.
    """

    def __init__(self) -> None:
        """Start with no active project or open database connection."""
        self._connection: sqlite3.Connection | None = None
        self._repository: ProjectRepository | None = None
        self._database_path: Path | None = None
        self._project: StoryProject | None = None

    @property
    def database_path(self) -> Path | None:
        """Return the active project's database path, if one is open."""
        return self._database_path

    @property
    def current_project(self) -> StoryProject | None:
        """Return the project most recently created, opened, or saved."""
        return self._project

    def create(self, database_path: str | Path, project: StoryProject) -> StoryProject:
        """Create a new project database and save the initial project snapshot.

        Args:
            database_path: Destination `.storydb` path. Existing files are
                rejected and never overwritten.
            project: Complete initial project to validate and persist.

        Returns:
            The same project object after it has been saved.

        Raises:
            FileExistsError: If a file already exists at the destination.
            ValueError: If the project is invalid.
            RuntimeError: If database creation or saving fails.
        """
        manager = DBConnection(database_path)
        connection = manager.create_database()
        repository = ProjectRepository(connection)
        try:
            repository.save(project)
        except Exception as save_error:
            cleanup_error: Exception | None = None
            try:
                connection.close()
            except Exception as close_error:
                cleanup_error = close_error
            try:
                manager.database_path.unlink(missing_ok=True)
            except OSError as file_cleanup_error:
                cleanup_error = file_cleanup_error
            if cleanup_error is not None:
                raise save_error from cleanup_error
            raise

        self._activate(connection, repository, manager.database_path, project)
        return project

    def open(self, database_path: str | Path) -> StoryProject:
        """Open a validated project database and load its project.

        The currently active project stays open if opening or loading the new
        database fails. On success, its connection is closed and replaced.

        Args:
            database_path: Existing `.storydb` file to open.

        Returns:
            The reconstructed project.

        Raises:
            FileNotFoundError: If the database file does not exist.
            ProjectNotFoundError: If the valid database contains no project.
            RuntimeError: If the database or project data is invalid.
        """
        manager = DBConnection(database_path)
        connection = manager.connect_existing()
        repository = ProjectRepository(connection)
        try:
            project = repository.load_project()
        except Exception:
            connection.close()
            raise

        self._activate(connection, repository, manager.database_path, project)
        return project

    def save(self, project: StoryProject | None = None) -> None:
        """Save a complete project snapshot to the active database.

        If ``project`` is omitted, save the active project object. Passing a
        project explicitly is useful when the UI replaces its in-memory model
        rather than mutating the existing instance.

        Raises:
            RuntimeError: If no project database is active.
            ValueError: If the project is invalid or its ID differs from the
                project stored in this database.
        """
        if self._repository is None or self._project is None:
            raise RuntimeError("No project database is open")

        project_to_save = project if project is not None else self._project
        self._repository.save(project_to_save)
        self._project = project_to_save

    def close(self) -> None:
        """Close the active database connection and clear the project state."""
        if self._connection is not None:
            self._connection.close()
        self._connection = None
        self._repository = None
        self._database_path = None
        self._project = None

    def _activate(
        self,
        connection: sqlite3.Connection,
        repository: ProjectRepository,
        database_path: Path,
        project: StoryProject,
    ) -> None:
        """Replace the active project after its create/open operation succeeds."""
        previous_connection = self._connection
        self._connection = connection
        self._repository = repository
        self._database_path = database_path
        self._project = project
        if previous_connection is not None:
            previous_connection.close()
