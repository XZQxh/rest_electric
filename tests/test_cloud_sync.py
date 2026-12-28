import sqlite3
import tempfile
import unittest
from pathlib import Path

from rest_electric.cloud_sync import push, snapshot


class CloudTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "source.db"
        db = sqlite3.connect(self.path)
        db.execute("create table readings(room_key, balance_cents, captured_at, source, raw_json)")
        for day, start, end in [(1, 1000, 800), (2, 800, 800), (3, 600, 400)]:
            for hour, balance in [(8, start), (22, end)]:
                db.execute("insert into readings values ('private',?,?, 'private','private')",
                           (balance, f"2026-01-0{day}T{hour:02}:00:00+08:00"))
        db.commit()
        db.close()

    def test_private_fields_and_quality(self):
        before = self.path.read_bytes()
        rows = snapshot(self.path)
        self.assertEqual(self.path.read_bytes(), before)
        self.assertNotIn("private", str(rows))
        self.assertEqual([r["flags"] for r in rows], [["partial"], ["flat"], ["after_flat"]])
        self.assertEqual(sum(r["used"] for r in rows), 600)

    def test_retry_and_incremental(self):
        rows = snapshot(self.path)
        remote = {}

        def request(route, data=None):
            if data is not None:
                remote.update({r["day"]: r for r in data})
            else:
                return list(remote.values())[int(route.split("offset=")[1]):][:2]

        self.assertEqual(push(rows, request), 3)
        self.assertEqual(push(rows, request), 0)
        remote[rows[0]["day"]] = dict(rows[0], revision="old")
        self.assertEqual(push(rows, request), 1)

    def test_missing_source_is_not_created(self):
        path = self.path.with_name("missing.db")
        with self.assertRaises(sqlite3.OperationalError):
            snapshot(path)
        self.assertFalse(path.exists())
