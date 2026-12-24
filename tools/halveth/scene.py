"""Portable scene and frame contracts. No renderer, filesystem or GPU calls.

Geometry is indexed triangles in integer millimetres. Each instance has one
translation and material. A render receipt binds one logical frame to its
measured output. Profiling and image-quality values come from the caller.
"""
from __future__ import annotations

import hashlib
import json
import math
import re


def _check(ok, message):
    if not ok:
        raise ValueError(message)


def _bytes(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(_bytes(value)).hexdigest()


def _fields(obj, names):
    _check(type(obj) is dict and set(obj) == set(names.split()), f"Expected fields {names}")


def _sha(value):
    _check(isinstance(value, str) and re.fullmatch("[a-f0-9]{64}", value), "Expected SHA-256")


def _ints(seq, size):
    _check(type(seq) is list and len(seq) == size and all(type(i) is int for i in seq),
           f"Expected {size} integer coordinates")


def _recipe(spec):
    _fields(spec, "seed chunk level version")
    _ints(spec["chunk"], 3)
    _check(type(spec["seed"]) is int and type(spec["level"]) is int and 0 <= spec["level"] <= 8,
           "Invalid seed or level")
    _check(spec["version"] == "pyramids/1", "Unsupported generator")


def generate(seed=19, chunk=(0, 0, 0), level=2, version="pyramids/1"):
    """Build a reproducible fixture. Level controls the cell grid, not a graphics setting."""
    spec = dict(seed=seed, chunk=list(chunk), level=level, version=version)
    _recipe(spec)
    assets = {}
    instances = []
    size = 2 ** level
    for i in range(size * size):
        token = digest([spec, i])
        height = 100 + (int(token[:2], 16) % 3) * 50
        mesh = {"vertices": [[0, 0, 0], [200, 0, 0], [200, 200, 0],
                             [0, 200, 0], [100, 100, height]],
                "triangles": [[0, 2, 1], [0, 3, 2], [0, 1, 4], [1, 2, 4], [2, 3, 4], [3, 0, 4]]}
        key = digest(mesh)
        assets.setdefault(key, mesh)
        at = [spec["chunk"][j]*size*250 + local for j, local in
              enumerate((i % size*250, i // size*250, 0))]
        instances.append(dict(id=token, mesh=key, translation_mm=at, material=1))
    return dict(schema="scene/1", generator=spec, assets=assets, instances=instances)


def summary(scene):
    """Validate identities and compare canonical geometry JSON payload sizes."""
    _fields(scene, "schema generator assets instances")
    _check(scene["schema"] == "scene/1", "Wrong scene schema")
    _recipe(scene["generator"])
    assets, instances = scene["assets"], scene["instances"]
    _check(type(assets) is dict and type(instances) is list and instances, "Empty scene")
    sizes = {}
    for key, mesh in assets.items():
        _fields(mesh, "vertices triangles")
        _check(key == digest(mesh), "Geometry hash mismatch")
        _check(type(mesh["vertices"]) is list and type(mesh["triangles"]) is list
               and mesh["triangles"], "Missing geometry")
        for vertex in mesh["vertices"]:
            _ints(vertex, 3)
        for tri in mesh["triangles"]:
            _ints(tri, 3)
            _check(len(set(tri)) == 3 and 0 <= min(tri) and max(tri) < len(mesh["vertices"]),
                   "Invalid triangle indices")
        sizes[key] = len(_bytes(mesh))
    ids, groups = set(), set()
    expanded = 0
    for item in instances:
        _fields(item, "id mesh translation_mm material")
        _sha(item["id"])
        _sha(item["mesh"])
        _check(item["id"] not in ids, "Duplicate occurrence")
        ids.add(item["id"])
        _check(item["mesh"] in assets, "Dangling mesh")
        _check(type(item["material"]) is int and item["material"] >= 0, "Invalid material")
        _ints(item["translation_mm"], 3)
        groups.add((item["mesh"], item["material"]))
        expanded += sizes[item["mesh"]]
    spec = scene["generator"]
    expected = {digest([spec, i]) for i in range(4**spec["level"])}
    _check(ids == expected, "Missing or unexpected occurrence")
    _check(set(assets) == {m for m, _ in groups}, "Unreferenced geometry")
    canonical = dict(scene, instances=sorted(instances, key=lambda a: a["id"]))
    inline = [dict(item, mesh=assets[item["mesh"]]) for item in canonical["instances"]]
    return dict(world_digest=digest(canonical), asset_digest=digest(assets),
                inline_json_bytes=len(_bytes(dict(canonical, assets={}, instances=inline))),
                shared_json_bytes=len(_bytes(canonical)),
                instances=len(ids), unique_meshes=len(sizes), mesh_material_groups=len(groups),
                expanded_geometry_bytes=expanded, shared_geometry_bytes=sum(sizes.values()),
                instance_table_bytes=len(_bytes(instances)))


def _positive(x):
    return type(x) in (float, int) and 0 < x <= 1e100 and math.isfinite(x)


def _validate(receipt):
    _fields(receipt, "schema frame backend image_digest metrics")
    _check(receipt["schema"] == "render/1", "Wrong render schema")
    _sha(receipt["image_digest"])
    _check(isinstance(receipt["backend"], str) and receipt["backend"].strip(), "Missing backend")
    f = receipt["frame"]
    _fields(f, "world_digest asset_digest tick timebase_hz resolution camera_digest light_digest hardware_digest")
    for field in ("world_digest", "asset_digest", "camera_digest", "light_digest", "hardware_digest"):
        _sha(f[field])
    _ints(f["resolution"], 2)
    _check(min(f["resolution"]) > 0 and type(f["tick"]) is int and f["tick"] >= 0
           and type(f["timebase_hz"]) is int and f["timebase_hz"] > 0, "Invalid frame")
    m = receipt["metrics"]
    _fields(m, "frame_ms gpu_ms gpu_timer draw_calls triangles vram_peak_bytes asset_bytes")
    _check(m["gpu_timer"] == "timestamp", "Explicit GPU timestamps required")
    for key in ("draw_calls", "triangles", "vram_peak_bytes", "asset_bytes"):
        _check(type(m[key]) is int and m[key] > 0, "Missing count " + key)
    for key in ("frame_ms", "gpu_ms"):
        samples = m[key]
        _check(type(samples) is list and samples and all(map(_positive, samples)),
               "Missing or invalid timing " + key)
    _check(len(m["frame_ms"]) == len(m["gpu_ms"]), "Unpaired timing samples")


def receipt(scene, *, tick, timebase_hz, resolution, camera_digest, light_digest,
            hardware_digest, backend, image_digest, metrics):
    """Images and settings must be digested by the producing renderer."""
    world = summary(scene)
    frame = dict(world_digest=world["world_digest"], asset_digest=world["asset_digest"],
                 tick=tick, timebase_hz=timebase_hz, resolution=list(resolution),
                 camera_digest=camera_digest, light_digest=light_digest,
                 hardware_digest=hardware_digest)
    result = dict(schema="render/1", frame=frame, backend=backend, image_digest=image_digest,
                  metrics=metrics)
    _validate(result)
    return json.loads(_bytes(result))


def _timings(m):
    def percentile(samples, p):
        return sorted(samples)[(len(samples)*p + 99)//100 - 1]
    result = {f"frame_ms_p{p}": percentile(m["frame_ms"], p) for p in (50, 95, 99)}
    result["gpu_ms_p50"] = percentile(m["gpu_ms"], 50)
    return result


def compare(reference, candidate, quality):
    """Paired external SSIM and like-for-like benchmark only, no quality threshold assumed."""
    for item in (reference, candidate):
        _validate(item)
    _check(reference["frame"] == candidate["frame"], "Different logical scene, frame or hardware")
    a, b = reference["metrics"], candidate["metrics"]
    _check(len(a["frame_ms"]) == len(b["frame_ms"]), "Different sample counts")
    _fields(quality, "reference_digest candidate_digest ssim")
    _check(quality["reference_digest"] == reference["image_digest"]
           and quality["candidate_digest"] == candidate["image_digest"], "Wrong image pair")
    ssim = quality["ssim"]
    _check(type(ssim) in (float, int) and -1 <= ssim <= 1, "Invalid SSIM")
    if reference["image_digest"] == candidate["image_digest"]:
        _check(ssim == 1, "Identical images imply unit SSIM")
    before, after = _timings(a), _timings(b)
    ratio = after["gpu_ms_p50"]/before["gpu_ms_p50"]
    _check(math.isfinite(ratio), "Timing ratio overflow")
    return dict(reference=before, candidate=after, ssim=ssim, gpu_median_reduction=1-ratio,
                draw_calls_saved=a["draw_calls"]-b["draw_calls"],
                peak_vram_bytes_saved=a["vram_peak_bytes"]-b["vram_peak_bytes"],
                comparison_digest=digest([reference, candidate, quality]))


def demo():
    scene = generate()
    result = summary(scene)
    return dict(value=result, source="synthetic", version=scene["generator"]["version"],
                assumptions=["integer millimetres", "canonical JSON byte counts"],
                uncertainty="No GPU, frame or image measurements",
                reproduction=scene["generator"], render_status="NOT_MEASURED")
