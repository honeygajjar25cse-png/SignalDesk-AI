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

    def test_delete_state(self):
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "state.sqlite3")
            with patch.dict(os.environ, {"SIGNALDESK_DB_PATH": path}):
                storage.save_state("workspace", "watchlist", ["ABC"])
                storage.delete_state("workspace", "watchlist")
                self.assertIsNone(storage.load_state("workspace", "watchlist"))


if __name__ == "__main__":
    unittest.main()
