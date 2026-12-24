"""Portable HALVETH scene contracts. Timing fixtures are synthetic."""
from copy import deepcopy
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import unittest

SPEC = spec_from_file_location("halveth_scene", Path(__file__).with_name("scene.py"))
scene = module_from_spec(SPEC)
SPEC.loader.exec_module(scene)


def example():
    return scene.receipt(
        scene.generate(), tick=40, timebase_hz=2400, resolution=(1920, 1080),
        camera_digest="a"*64, light_digest="b"*64, hardware_digest="c"*64,
        backend="fixture", image_digest="d"*64,
        metrics=dict(frame_ms=[10, 9, 20], gpu_ms=[8, 8, 9], gpu_timer="timestamp",
                     draw_calls=16, triangles=96, vram_peak_bytes=1024, asset_bytes=2080))


class Scenes(unittest.TestCase):
    def test_digest_and_replay(self):
        output = json.loads(json.dumps(scene.demo(), allow_nan=False))
        self.assertEqual(output["render_status"], "NOT_MEASURED")
        self.assertEqual(output["value"]["world_digest"],
                         "4c30e433209ee5d5d337e6eb602e30788cbd2b92b64b5542a91f884e18cda8a9")
        recipe = output["reproduction"]
        self.assertEqual(scene.summary(scene.generate(**recipe)), output["value"])
        for change in (dict(seed=20), dict(chunk=(1, 0, 0)), dict(level=1)):
            self.assertNotEqual(scene.summary(scene.generate(**change))["world_digest"],
                                output["value"]["world_digest"])
        for change in (dict(seed=True), dict(level=9), dict(version="unknown")):
            with self.assertRaises(ValueError):
                scene.generate(**change)

    def test_geometry_reuse_preserves_occurrences(self):
        data = scene.generate()
        initial = scene.summary(data)
        self.assertEqual((initial["instances"], initial["unique_meshes"]), (16, 3))
        self.assertLess(initial["shared_geometry_bytes"], initial["expanded_geometry_bytes"])
        self.assertLess(initial["shared_json_bytes"], initial["inline_json_bytes"])
        data["instances"].reverse()
        self.assertEqual(scene.summary(data), initial)
        data["instances"][0]["translation_mm"][0] += 1
        self.assertNotEqual(scene.summary(data)["world_digest"], initial["world_digest"])
        self.assertEqual(scene.summary(data)["asset_digest"], initial["asset_digest"])

    def test_no_lost_or_aliased_occurrences(self):
        data = scene.generate()
        first, second = data["instances"][:2]
        first["id"] = second["id"]
        with self.assertRaises(ValueError):
            scene.summary(data)
        data["instances"].pop(0)
        with self.assertRaises(ValueError):
            scene.summary(data)
        data = scene.generate()
        next(iter(data["assets"].values()))["vertices"][0][0] += 1
        with self.assertRaises(ValueError):
            scene.summary(data)


class RenderComparison(unittest.TestCase):
    def setUp(self):
        self.ref = example()
        self.new = deepcopy(self.ref)
        self.new.update(image_digest="e"*64, backend="reduced fixture")
        self.new["metrics"].update(gpu_ms=[5, 6, 4], draw_calls=3)
        self.quality = dict(ssim=.98, reference_digest="d"*64, candidate_digest="e"*64)

    def test_medians_and_counts(self):
        measured = scene.compare(self.ref, self.new, self.quality)
        self.assertEqual(measured["gpu_median_reduction"], .375)
        self.assertEqual(measured["draw_calls_saved"], 13)
        self.assertEqual(measured["candidate"]["frame_ms_p95"], 20)

    def test_reject_different_frames(self):
        for key in self.ref["frame"]:
            candidate = deepcopy(self.new)
            value = candidate["frame"][key]
            candidate["frame"][key] = ("f"*64 if isinstance(value, str) else
                                       [1280, 720] if isinstance(value, list) else value+1)
            with self.assertRaises(ValueError):
                scene.compare(self.ref, candidate, self.quality)

    def test_reject_missing_or_invalid_measurements(self):
        for field in self.new["metrics"]:
            candidate = deepcopy(self.new)
            del candidate["metrics"][field]
            with self.assertRaises(ValueError):
                scene.compare(self.ref, candidate, self.quality)
        for value in ([], [1, 2, float("nan")], [2, 0, 1], [1]):
            self.new["metrics"]["gpu_ms"] = value
            with self.assertRaises(ValueError):
                scene.compare(self.ref, self.new, self.quality)

    def test_wrong_image_quality_binding(self):
        for change in (dict(candidate_digest="f"*64), dict(ssim=float("nan")), dict(ssim=1.1)):
            with self.assertRaises(ValueError):
                scene.compare(self.ref, self.new, {**self.quality, **change})


if __name__ == "__main__":
    unittest.main()
