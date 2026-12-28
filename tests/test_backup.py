import sqlite3
import tempfile
import unittest
from pathlib import Path

from app.backup import backup_database


class BackupTests(unittest.TestCase):
    def test_backup_is_integrity_checked_and_readable(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "source.sqlite3"
            destination = Path(folder) / "backup" / "copy.sqlite3"
            with sqlite3.connect(source) as connection:
                connection.execute("CREATE TABLE sample (value TEXT)")
                connection.execute("INSERT INTO sample VALUES ('nest')")
            result = backup_database(str(source), str(destination))
            self.assertTrue(result.exists())
            with sqlite3.connect(result) as connection:
                self.assertEqual(connection.execute("PRAGMA integrity_check").fetchone()[0], "ok")
                self.assertEqual(connection.execute("SELECT value FROM sample").fetchone()[0], "nest")

    def test_source_and_destination_must_differ(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "source.sqlite3"
            with sqlite3.connect(source):
                pass
            with self.assertRaises(ValueError):
                backup_database(str(source), str(source))


if __name__ == "__main__":
    unittest.main()
