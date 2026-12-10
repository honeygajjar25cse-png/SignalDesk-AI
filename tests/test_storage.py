import os
import tempfile
import unittest
from unittest.mock import patch

import storage


class StorageTests(unittest.TestCase):
    def test_state_round_trip_and_workspace_isolation(self):
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "state.sqlite3")
            with patch.dict(os.environ, {"SIGNALDESK_DB_PATH": path}):
                storage.init_storage()
                storage.save_state("workspace-a", "evidence", [{"claim": "Revenue rose"}])
                self.assertEqual(
                    storage.load_state("workspace-a", "evidence", []),
                    [{"claim": "Revenue rose"}],
                )
                self.assertEqual(storage.load_state("workspace-b", "evidence", []), [])

    def test_missing_state_returns_default(self):
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "state.sqlite3")
            with patch.dict(os.environ, {"SIGNALDESK_DB_PATH": path}):
                self.assertEqual(storage.load_state("workspace", "missing", {"ok": True}), {"ok": True})

    def test_home_directory_paths_are_expanded_before_connecting(self):
        with tempfile.TemporaryDirectory() as directory:
            home = os.path.join(directory, "home")
            os.makedirs(home)
            with patch.dict(os.environ, {"HOME": home, "SIGNALDESK_DB_PATH": "~/signaldesk/state.sqlite3"}):
                expected = os.path.join(home, "signaldesk", "state.sqlite3")
                self.assertEqual(storage._database_path(), expected)
                storage.save_state("workspace", "key", {"saved": True})
                self.assertEqual(storage.load_state("workspace", "key"), {"saved": True})

    def test_empty_database_path_is_rejected(self):
        with patch.dict(os.environ, {"SIGNALDESK_DB_PATH": "   "}):
            with self.assertRaises(ValueError):
                storage._database_path()

    def test_in_memory_path_fails_clearly_instead_of_losing_state(self):
        with patch.dict(os.environ, {"SIGNALDESK_DB_PATH": ":memory:"}):
            with self.assertRaisesRegex(ValueError, "in-memory database is not supported"):
                storage.init_storage()

    def test_delete_state(self):
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "state.sqlite3")
            with patch.dict(os.environ, {"SIGNALDESK_DB_PATH": path}):
                storage.save_state("workspace", "watchlist", ["ABC"])
                storage.delete_state("workspace", "watchlist")
                self.assertIsNone(storage.load_state("workspace", "watchlist"))


if __name__ == "__main__":
    unittest.main()
