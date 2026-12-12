"""Garden job identity and interruption controls without model or network."""

import json, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch


@unittest.skipUnless(sys.platform.startswith("linux"), "Linux Garden worker")
class Resume(unittest.TestCase):
    def setUp(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
        self.addCleanup(sys.path.pop, 0)
        import garden_research as g

        self.g = g
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.base = Path(t.name)
        self.calls = []
        self.job = dict(
            case="test",
            variant="off",
            repetition_id=0,
            budget=dict(cycle_s=100, wall_s=5, disk_reserve_mib=1),
            sha256="a" * 64,
        )

    def worker(self, d, j, unit, pause, notify):
        self.calls.append(d)
        self.g.save(
            d / "result.json", dict(decision="SAT_MODEL_VERIFIED", execution="DONE")
        )
        return "DONE", 0

    def test_reuse_and_damage(self):
        jobs = [self.job, dict(self.job, repetition_id=1)]
        with patch.object(self.g, "watch", self.worker):
            self.g.process(self.base, jobs)
            self.g.process(self.base, jobs)
            self.assertEqual(len(self.calls), 2)
            (self.calls[0] / "result.json").write_text("{}")
            self.g.process(self.base, jobs)
            self.assertEqual(len(self.calls), 3)
            self.g.process(self.base, [dict(self.job, sha256="b" * 64)])
            self.assertEqual(len(self.calls), 4)

    def test_pause_no_work(self):
        (self.base / "pause").touch()
        with patch.object(self.g, "watch", self.worker):
            self.g.process(self.base, [self.job])
        self.assertFalse(self.calls)

    def test_no_unknown_stop(self):
        self.g.save(
            self.base / "status.json",
            dict(running=dict(unit="unrelated", id="a" * 64, attempt=1)),
        )
        with patch.object(self.g, "stop") as stop:
            self.assertRaises(ValueError, self.g.process, self.base, [self.job])
            stop.assert_not_called()


if __name__ == "__main__":
    unittest.main()
