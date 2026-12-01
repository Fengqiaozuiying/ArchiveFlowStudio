import json
import tempfile
import unittest
from pathlib import Path

from src.controllers.completed_record_store import CompletedRecordStore


class CompletedRecordStoreTests(unittest.TestCase):

    def test_batches_cycle_from_a_through_z_and_append_summary_rows(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            store = CompletedRecordStore(Path(temp_dir))

            first_batch, first_records = store.append_batch(
                "task", [{
                    "folder_name": "folder-a",
                    "summary": "success",
                }, {
                    "folder_name": "folder-b",
                    "summary": "success",
                }], "batch summary", 200,
                summary_start_time="2026-01-01T10:00:00",
                summary_end_time="2026-01-01T10:05:00")
            self.assertEqual(first_batch, "A")
            self.assertEqual([record["kind"] for record in first_records],
                             ["folder", "folder", "summary"])
            self.assertEqual(first_records[0]["sequence"], 1)
            self.assertEqual(first_records[1]["sequence"], 2)
            self.assertEqual(first_records[2]["start_time"],
                             "2026-01-01T10:00:00")
            self.assertEqual(first_records[2]["end_time"],
                             "2026-01-01T10:05:00")

            for index in range(25):
                batch, _ = store.append_batch(
                    "task", [{
                        "folder_name": f"folder-{index}",
                        "summary": "success",
                    }], "batch summary", 200)

            self.assertEqual(batch, "Z")
            batch, records = store.append_batch(
                "task", [{
                    "folder_name": "folder-next",
                    "summary": "success",
                }], "batch summary", 200)

            self.assertEqual(batch, "A")
            self.assertEqual(records[-1]["kind"], "summary")
            self.assertEqual(records[-1]["summary"], "batch summary")

    def test_retention_drops_oldest_rows_and_zero_disables_history(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            store = CompletedRecordStore(Path(temp_dir))
            store.append_batch(
                "task", [{
                    "folder_name": "old",
                    "summary": "old",
                }], "old batch", 2)

            _, records = store.append_batch(
                "task", [{
                    "folder_name": "new",
                    "summary": "new",
                }], "new batch", 2)

            self.assertEqual(len(records), 2)
            self.assertEqual(records[0]["folder_name"], "new")
            self.assertEqual(records[1]["kind"], "summary")
            self.assertEqual(store.load("task"), records)

            _, records = store.append_batch(
                "task", [{
                    "folder_name": "disabled",
                    "summary": "disabled",
                }], "disabled batch", 0)
            self.assertEqual(records, [])
            self.assertEqual(store.load("task"), [])

    def test_load_rejects_malformed_record_documents(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            store = CompletedRecordStore(Path(temp_dir))
            store.directory.mkdir(parents=True, exist_ok=True)
            (store.directory / "task.json").write_text(
                '{"last_batch":"invalid","records":[]}', encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "批次编号"):
                store.load("task")

    def test_load_assigns_sequences_to_legacy_folder_records(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            store = CompletedRecordStore(Path(temp_dir))
            store.directory.mkdir(parents=True, exist_ok=True)
            (store.directory / "task.json").write_text(
                json.dumps({
                    "last_batch":
                    "A",
                    "records": [{
                        "batch": "A",
                        "kind": "folder",
                        "folder_name": "first",
                        "start_time": "2026-01-01T10:00:00",
                        "end_time": "2026-01-01T10:02:00",
                    }, {
                        "batch": "A",
                        "kind": "folder",
                        "folder_name": "second",
                        "start_time": "2026-01-01T09:59:00",
                        "end_time": "2026-01-01T10:05:00",
                    }, {
                        "batch": "A",
                        "kind": "summary",
                    }],
                }),
                encoding="utf-8")

            records = store.load("task")

            self.assertEqual(
                [record["sequence"] for record in records[:2]], [1, 2])
            self.assertEqual(records[2]["start_time"],
                             "2026-01-01T09:59:00")
            self.assertEqual(records[2]["end_time"],
                             "2026-01-01T10:05:00")


if __name__ == "__main__":
    unittest.main()
