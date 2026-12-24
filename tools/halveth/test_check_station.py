from datetime import datetime, timezone
import json
import unittest
from check_station import read_job


class Job(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 24, 11, 0, 0, tzinfo=timezone.utc)
        self.job = dict(utc=self.now.isoformat(), gpu_hs=1024, active_jobs=1,
                        reported_state="MINING", freshness="FRESH", worker_session="omitted",
                        reward_target_match=True)

    def test_select_fields(self):
        d = read_job(json.dumps(self.job), self.now)
        self.assertEqual(d["status"], "ACTIVE")
        self.assertIs(d["reward_target_match"], True)
        self.assertNotIn("worker_session", d)

    def test_unavailable_stale_or_invalid(self):
        for value in (b"", b"not-json", b"[]"*20000, b"{}"):
            self.assertEqual(read_job(value, self.now)["status"], "UNKNOWN")
        for change in (dict(utc="2026-12-24T11:02:00Z"), dict(utc="2026-12-24T10:59:29Z"),
                       dict(active_jobs=True), dict(gpu_hs=float("nan")), dict(freshness="STALE")):
            result = read_job(json.dumps({**self.job, **change}), self.now)
            self.assertEqual(result["status"], "UNKNOWN")

    def test_inactive_is_not_confirmed(self):
        self.job["active_jobs"] = 0
        self.assertEqual(read_job(json.dumps(self.job), self.now)["status"], "NOT_CONFIRMED")
