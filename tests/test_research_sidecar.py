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
            d / "result.json",
            dict(
                decision="SAT_MODEL_VERIFIED",
                execution="DONE",
                source=j["sha256"],
                variant=j["variant"],
            ),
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

    def test_interrupted_time_is_reserved_even_after_phase_change(self):
        self.job["budget"].update(cycle_s=10, wall_s=8)

        def lost(d, j, unit, pause, notify):
            self.calls.append(d)
            notify("SOLVING")
            raise RuntimeError("interrupted")

        with patch.object(self.g, "watch", lost), patch.object(self.g, "stop"):
            self.assertRaises(RuntimeError, self.g.process, self.base, [self.job])
            self.assertEqual(self.g.process(self.base, [self.job]), 2)
            self.assertEqual(self.g.process(self.base, [self.job]), 2)
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.g.load(self.base / "status.json")["phase"], "BUDGET")

    def test_finished_attempt_releases_reservation(self):
        self.job["budget"].update(cycle_s=10, wall_s=8)
        with patch.object(self.g, "watch", self.worker):
            jobs = [self.job, dict(self.job, repetition_id=1)]
            self.assertEqual(self.g.process(self.base, jobs), 0)
        self.assertEqual(len(self.calls), 2)

    def test_timeout_binding_before_completion_and_reuse(self):
        result = dict(
            execution="TIMEOUT",
            decision="UNKNOWN",
            source=self.job["sha256"],
            variant=self.job["variant"],
        )

        def timeout(d, j, unit, pause, notify):
            self.calls.append(d)
            self.g.save(d / "result.json", result)
            return "TIMEOUT", 1

        with patch.object(self.g, "watch", timeout):
            self.assertEqual(self.g.process(self.base, [self.job]), 0)
            d = self.calls[-1]
            self.assertTrue(self.g.valid(d, self.job))
            for field in ("source", "variant"):
                with self.subTest(field=field):
                    bad = dict(result, **{field: "wrong"})
                    self.g.save(d / "result.json", bad)
                    marker = self.g.load(d / "complete.json")
                    marker["outputs"] = self.g.inventory(d)
                    self.g.save(d / "complete.json", marker)
                    self.assertFalse(self.g.valid(d, self.job))
                    with patch.dict(result, bad):
                        self.assertEqual(self.g.process(self.base, [self.job]), 2)
                    self.assertFalse((self.calls[-1] / "complete.json").exists())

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
