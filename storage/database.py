"""Create, open, and validate local Story Teller SQLite databases.

Run the integrated example from the repository root with::

    python -m storage.database

The example uses a temporary database and exercises creation, version reading,
validation, the current-version migration path, and reopening an existing file.
"""

import re
import sqlite3
from pathlib import Path


class DBConnection:
    """Manage the SQLite file and schema for one Story Teller project."""

    SCHEMA_VERSION = 1

    def __init__(self, database_path: str | Path):
        """Prepare paths for a project database without opening or creating it.

        Args:
            database_path: User-selected location of the project's `.storydb`
                file. Relative paths are resolved by the process working
                directory when SQLite opens the file.
        """
        self.database_path = Path(database_path).expanduser()
        self.schema_path = Path(__file__).with_name("schema.sql")

    @staticmethod
    def _configure_connection(connection: sqlite3.Connection) -> None:
        """Set connection options required by the project schema.

        Enables named-column row access and foreign-key enforcement. SQLite
        applies the foreign-key setting per connection.

        Args:
            connection: Open SQLite connection to configure.

        Raises:
            sqlite3.DatabaseError: If foreign-key enforcement cannot be enabled.
        """
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        enabled = connection.execute("PRAGMA foreign_keys").fetchone()[0]
        if enabled != 1:
            raise sqlite3.DatabaseError("Could not enable SQLite foreign key checks")

    def connect_existing(self) -> sqlite3.Connection:
        """Open and validate an existing project database.

        Uses SQLite read/write URI mode so a missing file cannot be created by
        mistake. The returned connection remains open; the caller must close
        it when finished.

        Returns:
            A configured connection to a valid, supported project database.

        Raises:
            FileNotFoundError: If the project database path is missing.
            RuntimeError: If its schema version or schema is unsupported/invalid.
            sqlite3.Error: If SQLite cannot open or configure the database.
        """
        if not self.database_path.is_file():
            raise FileNotFoundError(f"Project database not found: {self.database_path}")

        uri = f"{self.database_path.resolve().as_uri()}?mode=rw"
        connection = sqlite3.connect(uri, uri=True)
        try:
            self._configure_connection(connection)
            version = self.get_schema_version(connection)
            if version > self.SCHEMA_VERSION:
                raise RuntimeError(
                    f"Project database schema version {version} is newer than "
                    f"the supported version {self.SCHEMA_VERSION}"
                )
            if version < self.SCHEMA_VERSION:
                self.database_migrate(connection, version, self.SCHEMA_VERSION)
            self.validate_database(connection)
        except (sqlite3.Error, RuntimeError, OSError):
            connection.close()
            raise
        return connection

    def create_database(self) -> sqlite3.Connection:
        """Create a new database file and initialize it from ``schema.sql``.

        The target path is created exclusively, so an existing file is never
        overwritten. If initialization fails, the connection is closed and the
        partial file created by this call is removed when possible.

        Returns:
            An open connection to the initialized project database. The caller
            is responsible for closing it.

        Raises:
            FileExistsError: If a file already exists at the target path.
            RuntimeError: If the file or schema cannot be initialized.
        """
        if self.database_path.exists():
            raise FileExistsError(f"Project database already exists: {self.database_path}")

        connection: sqlite3.Connection | None = None
        created_file = False
        try:
            # Exclusive file creation closes the race between exists() and connect().
            # It also ensures this function only cleans up a file it created itself.
            with self.database_path.open("xb"):
                created_file = True

            connection = sqlite3.connect(str(self.database_path))
            self._configure_connection(connection)
            schema_sql = self.schema_path.read_text(encoding="utf-8")
            connection.executescript(schema_sql)
            self.validate_database(connection)
            return connection
        except FileExistsError:
            raise FileExistsError(
                f"Project database already exists: {self.database_path}"
            ) from None
        except (OSError, sqlite3.Error, RuntimeError) as err:
            if connection is not None:
                if connection.in_transaction:
                    connection.rollback()
                connection.close()

            cleanup_error: OSError | None = None
            if created_file:
                try:
                    self.database_path.unlink(missing_ok=True)
                except OSError as cleanup_exc:
                    cleanup_error = cleanup_exc

            message = f"Could not create project database at {self.database_path}"
            if cleanup_error is not None:
                message += f"; partial database file could not be removed: {cleanup_error}"
            raise RuntimeError(message) from err

    def get_schema_version(self, connection: sqlite3.Connection) -> int:
        """Return the integer stored in SQLite's ``user_version`` pragma.

        A database with no version set returns ``0``; the caller decides
        whether that version is supported.

        Args:
            connection: Open connection to the database being inspected.

        Returns:
            The database schema version.

        Raises:
            RuntimeError: If SQLite cannot return the version value.
        """
        try:
            schema_version = connection.execute("PRAGMA user_version").fetchone()
        except sqlite3.Error as err:
            raise RuntimeError("Could not read the database schema version") from err
        if schema_version is None:
            raise RuntimeError("Could not read the database schema version")
        return int(schema_version[0])

    def validate_database(self, connection: sqlite3.Connection) -> None:
        """Check integrity and require the exact schema supported by this app.

        Checks the schema version, SQLite page integrity, foreign-key
        consistency, that foreign-key enforcement is active, and that declared
        tables/indexes match the checked-in schema SQL.

        Args:
            connection: Open connection to the database being validated.

        Raises:
            RuntimeError: If the version, integrity, references, or schema is
                unsupported or invalid.
            sqlite3.Error: Wrapped as ``RuntimeError`` if a validation query
                fails.
            OSError: If the canonical schema file cannot be read.
        """
        try:
            version = self.get_schema_version(connection)
            if version != self.SCHEMA_VERSION:
                raise RuntimeError(
                    f"Expected database schema version {self.SCHEMA_VERSION}; "
                    f"found {version}"
                )

            integrity_results = [
                row[0] for row in connection.execute("PRAGMA integrity_check")
            ]
            if integrity_results != ["ok"]:
                raise RuntimeError(
                    f"Database integrity check failed: {integrity_results}"
                )

            foreign_key_errors = connection.execute(
                "PRAGMA foreign_key_check"
            ).fetchall()
            if foreign_key_errors:
                details = [tuple(row) for row in foreign_key_errors]
                raise RuntimeError(
                    f"Database has foreign-key violations: {details}"
                )

            if connection.execute("PRAGMA foreign_keys").fetchone()[0] != 1:
                raise RuntimeError("Foreign-key enforcement is disabled")

            # Compare the complete declared schema, not just table/column names.
            # This also detects missing primary/foreign keys, checks, and indexes.
            expected_schema = self._schema_signature_from_source()
            actual_schema = self._schema_signature(connection)
            if actual_schema != expected_schema:
                missing = sorted(set(expected_schema) - set(actual_schema))
                unexpected = sorted(set(actual_schema) - set(expected_schema))
                changed = sorted(
                    key
                    for key in set(expected_schema) & set(actual_schema)
                    if expected_schema[key] != actual_schema[key]
                )
                details = []
                if missing:
                    details.append(f"missing objects: {missing}")
                if unexpected:
                    details.append(f"unexpected objects: {unexpected}")
                if changed:
                    details.append(f"changed definitions: {changed}")
                raise RuntimeError(
                    "Database schema does not match the supported schema: "
                    + "; ".join(details)
                )

        except sqlite3.Error as exc:
            raise RuntimeError("Could not validate the project database") from exc

    def _schema_signature_from_source(self) -> dict[tuple[str, str], tuple[str, str]]:
        """Build the canonical table/index signature from ``schema.sql``.

        Executes the checked-in schema in an in-memory database, then reads
        SQLite's stored definitions. This lets validation compare actual SQL
        constraints and indexes, not only object names.

        Returns:
            Mapping of `(object type, object name)` to table name and normalized
            SQL definition.

        Raises:
            OSError: If `schema.sql` cannot be read.
            sqlite3.Error: If the schema script is invalid.
        """
        schema_sql = self.schema_path.read_text(encoding="utf-8")
        reference = sqlite3.connect(":memory:")
        try:
            self._configure_connection(reference)
            reference.executescript(schema_sql)
            return self._schema_signature(reference)
        finally:
            reference.close()

    @staticmethod
    def _schema_signature(
        connection: sqlite3.Connection,
    ) -> dict[tuple[str, str], tuple[str, str]]:
        """Read normalized SQL definitions for non-internal tables and indexes.

        Args:
            connection: Open database whose declared schema should be read.

        Returns:
            A stable mapping keyed by object type and name. Whitespace is
            normalized so formatting alone does not cause a schema mismatch.
        """
        rows = connection.execute(
            "SELECT type, name, tbl_name, sql FROM sqlite_master "
            "WHERE type IN ('table', 'index') "
            "AND name NOT LIKE 'sqlite_%' AND sql IS NOT NULL"
        )
        return {
            (row[0], row[1]): (
                row[2],
                re.sub(r"\s+", " ", row[3]).strip().rstrip(";"),
            )
            for row in rows
        }

    def database_migrate(self, connection: sqlite3.Connection, from_version: int, to_version: int) -> None:
        """Migrate between schema versions when a supported path exists.

        Version 1 is currently the first supported schema, so same-version
        requests are a no-op and all other transitions are rejected. Add
        numbered, transactional migrations here when a later schema version
        introduces a defined upgrade path.

        Args:
            connection: Open connection to the database to migrate.
            from_version: Version currently stored in the database.
            to_version: Version required by this application.

        Raises:
            RuntimeError: If the transition is backward or has no implemented
                migration path.
        """
        if from_version == to_version:
            return
        if from_version > to_version:
            raise RuntimeError(
                f"Cannot migrate newer schema version {from_version} "
                f"back to {to_version}"
            )

        # Version 1 is the first supported schema. Do not guess how to upgrade
        # unversioned or older databases; add numbered migrations when needed.
        raise RuntimeError(
            f"No supported migration path from schema version {from_version} "
            f"to {to_version}"
        )


if __name__ == "__main__":
    from contextlib import closing
    from tempfile import TemporaryDirectory

    with TemporaryDirectory(prefix="story-teller-db-example-") as temp_dir:
        manager = DBConnection(Path(temp_dir) / "Example.storydb")

        with closing(manager.create_database()) as connection:
            version = manager.get_schema_version(connection)
            manager.validate_database(connection)
            manager.database_migrate(connection, version, manager.SCHEMA_VERSION)

        with closing(manager.connect_existing()) as connection:
            print(
                "Opened validated project database at schema version "
                f"{manager.get_schema_version(connection)}"
            )
