"""Offline, paired instancing probe. Run with python -I -B scene_benchmark.py.

Uses an optional ModernGL standalone context, or Linux desktop OpenGL with
surfaceless EGL 1.5. No window, files, downloads, model or device selection.
The result is a probe, not a render/1 receipt. No peak VRAM or GPU timings
are inferred from GL buffer sizes or elapsed host time.
"""
from __future__ import annotations

from contextlib import contextmanager, ExitStack
import ctypes as c
import hashlib
import json
from pathlib import Path
import struct
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scene

SIZE = 160
WARMUP_PAIRS = 4
SAMPLE_PAIRS = 100
VERT = """#version 330 core
layout(location=0) in vec3 position;
layout(location=1) in vec3 offset_mm;
out float height;
void main() {
    vec3 p = position + offset_mm;
    gl_Position = vec4((p.xy + 25.0) / 500.0 - 1.0, -p.z/300.0, 1.0);
    height = p.z/200.0;
}
"""
FRAG = """#version 330 core
in float height;
out vec4 color;
void main() { color = vec4(1., height, .25, 1.); }
"""


class Unavailable(Exception):
    pass


def batches(world, grouped):
    groups = {}
    for item in world["instances"]:
        key = (item["mesh"], item["material"] if grouped else item["id"])
        groups.setdefault(key, []).append(item["translation_mm"])
    for (mesh, _), translations in groups.items():
        data = world["assets"][mesh]
        def pack(fmt, rows):
            return b"".join(struct.pack("=" + fmt, *row) for row in rows)
        yield (pack("3f", data["vertices"]), pack("3I", data["triangles"]),
               pack("3f", translations), len(translations))


@contextmanager
def modern():
    try:
        import moderngl as gl
    except (ImportError, OSError) as exc:
        raise Unavailable("ModernGL unavailable") from exc
    for options in ([{"backend": "egl"}, {}] if sys.platform == "linux" else [{}]):
        try:
            ctx = gl.create_standalone_context(require=330, **options)
            break
        except Exception:
            continue
    else:
        raise Unavailable("No standalone ModernGL 3.3 context")
    with ExitStack() as stack:
        stack.callback(ctx.release)
        def keep(obj):
            stack.callback(obj.release)
            return obj
        target = keep(ctx.simple_framebuffer((SIZE, SIZE), components=4))
        target.use()
        program = keep(ctx.program(vertex_shader=VERT, fragment_shader=FRAG))

        def prepare(vertices, indices, offsets, count):
            v, i, t = [keep(ctx.buffer(data)) for data in (vertices, indices, offsets)]
            array = keep(ctx.vertex_array(program, [(v, "3f", "position"),
                                                     (t, "3f/i", "offset_mm")], i))
            return v.size + i.size + t.size, lambda: array.render(gl.TRIANGLES, instances=count)

        def read():
            pixels = target.read(components=4)
            if ctx.error != "GL_NO_ERROR":
                raise RuntimeError("ModernGL framebuffer error")
            return pixels
        info = dict(backend="moderngl", renderer=ctx.info["GL_RENDERER"],
                    version=ctx.info["GL_VERSION"],
                    timer_extension="GL_ARB_timer_query" in ctx.extensions)
        yield info, prepare, target.clear, read


@contextmanager
def native():
    """Private, one-shot Mesa EGL context. GL resources die with the context."""
    if sys.platform != "linux":
        raise Unavailable("Native EGL fallback requires Linux")
    P, I, U, F = c.c_void_p, c.c_int, c.c_uint, c.c_float
    def bind(lib, name, result, *args):
        try:
            fn = getattr(lib, name)
        except AttributeError as exc:
            raise Unavailable(name) from exc
        fn.argtypes, fn.restype = args, result
        return fn
    try:
        egl, gl = c.CDLL("libEGL.so.1"), c.CDLL("libGL.so.1")
    except OSError as exc:
        raise Unavailable("Linux EGL or GL missing") from exc
    def attributes(*pairs):
        return (I * (len(pairs) + 1))(*pairs, 0x3038)
    display = bind(egl, "eglGetPlatformDisplay", P, U, P, P)(0x31DD, None, None)
    if not display or not bind(egl, "eglInitialize", U, P, P, P)(display, None, None):
        raise Unavailable("No surfaceless EGL platform")
    with ExitStack() as stack:
        stack.callback(bind(egl, "eglTerminate", U, P), display)
        config, count = P(), I()
        # Pbuffer, desktop OpenGL, RGBA8.
        cfg = attributes(0x3033, 1, 0x3040, 8, 0x3024, 8, 0x3023, 8, 0x3022, 8, 0x3021, 8)
        choose = bind(egl, "eglChooseConfig", U, P, P, P, I, P)
        if not (bind(egl, "eglBindAPI", U, U)(0x30A2) and
                choose(display, cfg, c.byref(config), 1, c.byref(count)) and count.value):
            raise Unavailable("No EGL display configuration")
        dims = attributes(0x3057, SIZE, 0x3056, SIZE)
        surface = bind(egl, "eglCreatePbufferSurface", P, P, P, P)(display, config, dims)
        if not surface:
            raise Unavailable("No EGL pbuffer")
        stack.callback(bind(egl, "eglDestroySurface", U, P, P), display, surface)
        req = attributes(0x3098, 3, 0x30FB, 3, 0x30FD, 1)
        ctx = bind(egl, "eglCreateContext", P, P, P, P, P)(display, config, None, req)
        if not ctx:
            raise Unavailable("OpenGL 3.3 core unavailable")
        stack.callback(bind(egl, "eglDestroyContext", U, P, P), display, ctx)
        current = bind(egl, "eglMakeCurrent", U, P, P, P, P)
        if not current(display, surface, surface, ctx):
            raise Unavailable("EGL make current failed")
        stack.callback(current, display, None, None, None)

        def call(name, *args, result=None):
            return bind(gl, "gl" + name, result, *args)
        strings = call("GetString", U, result=c.c_char_p)
        bits = I()
        call("GetQueryiv", U, U, P)(0x8E28, 0x8864, c.byref(bits))
        info = dict(backend="egl-opengl", renderer=strings(0x1F01).decode(),
                    version=strings(0x1F02).decode(), timestamp_counter_bits=bits.value)
        program = call("CreateProgram", result=U)()
        ok = I()
        for stage, source in ((0x8B31, VERT), (0x8B30, FRAG)):
            shader = call("CreateShader", U, result=U)(stage)
            code = c.c_char_p(source.encode())
            call("ShaderSource", U, I, P, P)(shader, 1, c.byref(code), None)
            call("CompileShader", U)(shader)
            call("GetShaderiv", U, U, P)(shader, 0x8B81, c.byref(ok))
            if not ok.value:
                raise RuntimeError("GL shader compilation failed")
            call("AttachShader", U, U)(program, shader)
        call("LinkProgram", U)(program)
        call("GetProgramiv", U, U, P)(program, 0x8B82, c.byref(ok))
        if not ok.value:
            raise RuntimeError("GL program link failed")
        call("UseProgram", U)(program)
        call("Viewport", I, I, I, I)(0, 0, SIZE, SIZE)
        bind_array = call("BindVertexArray", U)
        submit = call("DrawElementsInstanced", U, I, U, P, I)

        def prepare(vertices, indices, offsets, instances):
            vao = U()
            call("GenVertexArrays", I, P)(1, c.byref(vao))
            bind_array(vao)
            total = 0
            for index, data in enumerate((vertices, offsets, indices)):
                target = 0x8892 if index < 2 else 0x8893
                buf, size = U(), I()
                call("GenBuffers", I, P)(1, c.byref(buf))
                call("BindBuffer", U, U)(target, buf)
                call("BufferData", U, c.c_ssize_t, P, U)(target, len(data), data, 0x88E4)
                call("GetBufferParameteriv", U, U, P)(target, 0x8764, c.byref(size))
                total += size.value
                if index < 2:
                    call("EnableVertexAttribArray", U)(index)
                    call("VertexAttribPointer", U, I, U, c.c_ubyte, I, P)(index, 3, 0x1406, 0, 0, None)
                    call("VertexAttribDivisor", U, U)(index, index)
            def draw():
                bind_array(vao)
                submit(4, len(indices)//4, 0x1405, None, instances)
            return total, draw

        def read():
            raw = c.create_string_buffer(SIZE*SIZE*4)
            call("ReadPixels", I, I, I, I, U, U, P)(0, 0, SIZE, SIZE, 0x1908, 0x1401, raw)
            if call("GetError", result=U)():
                raise RuntimeError("OpenGL error")
            return raw.raw
        yield info, prepare, lambda: call("Clear", U)(0x4000), read


def _prepare_path(world, grouped, prepare, clear, read):
    """Allocate once per path. Timed samples include the synchronizing readback."""
    buffers = triangles = calls = 0
    draws = []
    for vertices, indices, offsets, count in batches(world, grouped):
        size, draw = prepare(vertices, indices, offsets, count)
        if size != len(vertices) + len(indices) + len(offsets):
            raise RuntimeError("Buffer size mismatch")
        buffers += size
        triangles += count * len(indices)//12
        draws.append(draw)
        calls += 1

    def sample():
        start = time.perf_counter_ns()
        clear()
        for draw in draws:
            draw()
        pixels = read()
        elapsed = time.perf_counter_ns() - start
        # Fixed 4x4 grid. A blank image or missing cell must not pass by equality.
        if len(pixels) != SIZE*SIZE*4 or pixels[0] or any(
                pixels[4*(y*SIZE+x)] != 255 for y in range(20, SIZE, 40) for x in range(20, SIZE, 40)):
            raise RuntimeError("Unexpected framebuffer coverage")
        return dict(image_digest=hashlib.sha256(pixels).hexdigest(), draw_calls=calls,
                    buffer_bytes=buffers, triangles=triangles, host_clear_to_readback_ns=elapsed)
    return sample


def frame(world, grouped, prepare, clear, read):
    return _prepare_path(world, grouped, prepare, clear, read)()


def _measure(paths):
    """Alternate AB/BA to balance first-position effects, keep raw observations."""
    for i in range(WARMUP_PAIRS):
        for sample in paths[::-1] if i % 2 else paths:
            sample()
    rows = [[], []]
    for i in range(SAMPLE_PAIRS):
        for index in ((1, 0) if i % 2 else (0, 1)):
            rows[index].append(paths[index]())
    return tuple(_summarize(path) for path in rows)


def _summarize(rows):
    timings = [r["host_clear_to_readback_ns"] for r in rows]
    if not all(type(t) is int and t > 0 for t in timings):
        raise RuntimeError("Invalid host timing")
    ordered = sorted(timings)
    result = dict(rows[0])
    # Keep the original single observation available. Percentiles use nearest rank.
    result["host_samples_ns"] = timings
    result["stable_image"] = all(r["image_digest"] == result["image_digest"] for r in rows)
    for p in (50, 95, 99):
        rank = (len(rows)*p + 99)//100
        result[f"frame_ms_p{p}"] = ordered[rank-1] / 1_000_000
    return result


def _renderer_kind(renderer):
    # An unrecognized name is not evidence that a discrete GPU ran the probe.
    software = ("llvmpipe", "softpipe", "swrast", "swiftshader", "software rasterizer",
                "microsoft basic render driver", "gdi generic")
    return "software" if any(name in renderer.lower() for name in software) else "unverified"


def run():
    world = scene.generate()
    summary = scene.summary(world)
    with ExitStack() as stack:
        try:
            ctx = stack.enter_context(modern())
        except Unavailable:
            ctx = stack.enter_context(native())
        device, *ops = ctx
        device["renderer_kind"] = _renderer_kind(device["renderer"])
        a, b = _measure([_prepare_path(world, grouping, *ops) for grouping in (False, True)])
    match = (a["stable_image"] and b["stable_image"] and a["image_digest"] == b["image_digest"] and
             a["triangles"] == b["triangles"] and a["draw_calls"] == summary["instances"]
             and b["draw_calls"] == summary["mesh_material_groups"])
    return dict(status="MATCH" if match else "MISMATCH", source="synthetic", device=device,
                generator=world["generator"], asset_digest=summary["asset_digest"],
                geometry_json_bytes=summary["shared_geometry_bytes"],
                world_digest=summary["world_digest"], resolution=[SIZE, SIZE], format="RGBA8",
                reference=a, instanced=b, gpu_timer="NOT_MEASURED", gpu_ms=None,
                vram_peak_bytes=None, buffer_scope="vertex + index + translation buffers per path",
                warmup_pairs=WARMUP_PAIRS, sample_pairs=SAMPLE_PAIRS, order="alternating AB/BA",
                timing_scope="host clear through synchronous readback, nearest-rank percentiles",
                comparison=dict(draw_calls_saved=a["draw_calls"]-b["draw_calls"],
                                buffer_bytes_saved=a["buffer_bytes"]-b["buffer_bytes"],
                                host_p50_delta_ms=b["frame_ms_p50"]-a["frame_ms_p50"])
                if match else None)


def main():
    try:
        output = run()
    except Unavailable as exc:
        output = dict(status="UNAVAILABLE", reason=str(exc))
    except Exception as exc:
        output = dict(status="ERROR", reason=str(exc))
    print(json.dumps(output, sort_keys=True))
    return {"MATCH": 0, "UNAVAILABLE": 2}.get(output["status"], 1)


if __name__ == "__main__":
    sys.exit(main())
