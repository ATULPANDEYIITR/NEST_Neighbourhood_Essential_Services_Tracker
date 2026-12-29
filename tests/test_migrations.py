import tempfile
import unittest
from pathlib import Path

from app.database import SQLiteDatabase


class MigrationTests(unittest.TestCase):
    def test_schema_migration_is_applied_once_and_persisted(self):
        with tempfile.TemporaryDirectory() as folder:
            database_path = str(Path(folder) / "nest.sqlite3")
            database = SQLiteDatabase(database_path)
            with database.read() as connection:
                rows = connection.execute(
                    "SELECT version, name FROM schema_migrations ORDER BY version"
                ).fetchall()
                self.assertEqual([row["version"] for row in rows], [1, 2, 3, 4])
            database.initialize()
            with database.read() as connection:
                count = connection.execute("SELECT COUNT(*) FROM schema_migrations").fetchone()[0]
                self.assertEqual(count, 4)
            database.close()

            reopened = SQLiteDatabase(database_path)
            with reopened.read() as connection:
                self.assertEqual(
                    connection.execute("SELECT COUNT(*) FROM services").fetchone()[0], 0
                )
                self.assertEqual(
                    connection.execute("SELECT COUNT(*) FROM rate_limit_buckets").fetchone()[0], 0
                )
            reopened.close()


if __name__ == "__main__":
    unittest.main()
