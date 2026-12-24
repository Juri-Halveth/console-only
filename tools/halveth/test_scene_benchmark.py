"""Optional real framebuffer probe and deterministic failure paths."""
from contextlib import nullcontext, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scene_benchmark as probe


class BenchmarkTests(unittest.TestCase):
    def test_batching_preserves_all_instances(self):
        world = probe.scene.generate()
        def occurrences(grouped):
            return sorted((verts, inds, offsets[i*12:(i+1)*12])
                          for verts, inds, offsets, n in probe.batches(world, grouped)
                          for i in range(n))
        self.assertEqual(len(occurrences(False)), 16)
        self.assertEqual(occurrences(False), occurrences(True))

    def test_identical_empty_frames_are_not_evidence(self):
        calls = []
        def prepare(v, i, t, count):
            return len(v)+len(i)+len(t), lambda: calls.append(count)
        with self.assertRaisesRegex(RuntimeError, "coverage"):
            probe.frame(probe.scene.generate(), True, prepare, lambda: None,
                        lambda: bytes(probe.SIZE**2 * 4))
        self.assertEqual((len(calls), sum(calls)), (3, 16))

    def test_no_backend_is_explicit(self):
        buf = StringIO()
        with patch.object(probe, "modern", side_effect=probe.Unavailable("no modern")), \
             patch.object(probe, "native", side_effect=probe.Unavailable("no egl")), \
             redirect_stdout(buf):
            self.assertEqual(probe.main(), 2)
        self.assertEqual(json.loads(buf.getvalue())["status"], "UNAVAILABLE")

    def test_paired_nearest_ranks_exclude_warmups(self):
        order = []
        def fake(name, multiple):
            durations = iter([1000] * 4 + list(range(100, 0, -1)))
            def sample():
                order.append(name)
                return dict(host_clear_to_readback_ns=next(durations)*multiple*1_000_000,
                            image_digest="same")
            return sample
        a, b = probe._measure([fake("A", 1), fake("B", 2)])
        self.assertEqual("".join(order), "ABBA" * 52)
        self.assertEqual(a["host_clear_to_readback_ns"], 100_000_000)
        self.assertEqual([a[f"frame_ms_p{p}"] for p in (50, 95, 99)], [50, 95, 99])
        self.assertEqual([b[f"frame_ms_p{p}"] for p in (50, 95, 99)], [100, 190, 198])
        with self.assertRaisesRegex(RuntimeError, "timing"):
            probe._summarize([dict(host_clear_to_readback_ns=0)])

    def test_late_image_change_disables_comparison_and_allocations_are_reused(self):
        allocations = []
        def prepare(v, i, t, count):
            allocations.append(count)
            return len(v)+len(i)+len(t), lambda: None
        image = bytearray(probe.SIZE**2 * 4)
        for x in range(20, probe.SIZE, 40):
            for y in range(20, probe.SIZE, 40):
                image[4*(y*probe.SIZE+x)] = 255
        images = iter([bytes(image)]*7 + [bytes(image[:-1])+b"1"])
        backend = ({"renderer": "LLVMpipe (test)"}, prepare, lambda: None, lambda: next(images))
        with patch.object(probe, "modern", return_value=nullcontext(backend)), \
                patch.object(probe, "WARMUP_PAIRS", 0), patch.object(probe, "SAMPLE_PAIRS", 4), \
                patch.object(probe.time, "perf_counter_ns", side_effect=range(16)):
            result = probe.run()
        self.assertEqual(len(allocations), 19)
        self.assertEqual(result["device"]["renderer_kind"], "software")
        self.assertEqual(probe._renderer_kind("unknown device"), "unverified")
        self.assertEqual(result["status"], "MISMATCH")
        self.assertIsNone(result["comparison"])
        self.assertFalse(result["reference"]["stable_image"])
        self.assertTrue(result["instanced"]["stable_image"])

    def test_real_render_if_supported(self):
        proc = subprocess.run([sys.executable, "-I", "-B", probe.__file__],
                              capture_output=True, timeout=30)
        self.assertIn(proc.returncode, (0, 2), (proc.stdout, proc.stderr))
        result = json.loads(proc.stdout)
        if proc.returncode == 2:
            self.assertEqual(result["status"], "UNAVAILABLE")
            self.skipTest(result["reason"])
        self.assertEqual(result["status"], "MATCH")
        a, b = result["reference"], result["instanced"]
        self.assertEqual(a["image_digest"], b["image_digest"])
        self.assertEqual((a["draw_calls"], b["draw_calls"]), (16, 3))
        self.assertEqual((a["buffer_bytes"], b["buffer_bytes"]), (2304, 588))
        self.assertEqual((a["triangles"], b["triangles"]), (96, 96))
        for path in (a, b):
            self.assertTrue(path["stable_image"])
            self.assertEqual(len(path["host_samples_ns"]), 100)
            self.assertLessEqual(path["frame_ms_p50"], path["frame_ms_p95"])
            self.assertLessEqual(path["frame_ms_p95"], path["frame_ms_p99"])
        self.assertEqual(result["comparison"]["draw_calls_saved"], 13)
        self.assertEqual(result["comparison"]["buffer_bytes_saved"], 1716)
        self.assertEqual(result["generator"], probe.scene.generate()["generator"])
        self.assertIsNone(result["gpu_ms"])
        self.assertIsNone(result["vram_peak_bytes"])


if __name__ == "__main__":
    unittest.main()
