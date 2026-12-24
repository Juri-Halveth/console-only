"""Optional real framebuffer probe and deterministic failure paths."""
from contextlib import redirect_stdout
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
        self.assertIsNone(result["gpu_ms"])
        self.assertIsNone(result["vram_peak_bytes"])


if __name__ == "__main__":
    unittest.main()
