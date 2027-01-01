"""Compiles raytracer.c the first time it is needed, and runs it on all processor cores."""
import ctypes
import hashlib
import os
import platform
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
CACHE = HERE.parent / ".cache"


class Mat(ctypes.Structure):
    _fields_ = [("a", ctypes.c_void_p), ("m", ctypes.c_void_p), ("n", ctypes.c_void_p), *[(x, ctypes.c_int) for x in ("aw", "ah", "mw", "mh", "nw", "nh")],
                ("cut", ctypes.c_float), ("two", ctypes.c_int), ("tint", ctypes.c_float * 3)]


def library():
    source = HERE / "raytracer.c"
    tag = hashlib.sha1(source.read_bytes()).hexdigest()[:10]
    lib = CACHE / f"raytracer-{tag}-{platform.system().lower()}-{platform.machine().lower()}{'.dll' if os.name == 'nt' else '.so'}"
    if not lib.exists():
        CACHE.mkdir(exist_ok=True)
        options = ["-O3", "-ffast-math", "-fno-sanitize=undefined", "-shared", str(source), "-o", str(lib)] + ([] if os.name == "nt" else ["-fPIC", "-lm"])
        tried = []
        for compiler in ([os.environ.get("CC")], [shutil.which("gcc")], [sys.executable, "-m", "ziglang", "cc"], [shutil.which("clang")]):
            if not compiler[0]:
                continue
            r = subprocess.run([*compiler, *options], capture_output=True, text=True)
            if r.returncode == 0 and lib.exists():
                break
            tried.append(f"{' '.join(compiler)}: {(r.stderr or r.stdout).strip()[-400:]}")
        else:
            raise SystemExit("No C compiler worked for the renderer. Run: python -m pip install -r requirements.txt\n" + "\n".join(tried))
    return ctypes.CDLL(str(lib))


_lib = None


def trace(scene, camera, light, width, height, spp, water=None):
    """Render to a float RGBA array. water = (lowest y, slice height, [[x from, x to], ...]) cuts a hull at the waterline."""
    global _lib
    _lib = _lib or library()
    f4 = lambda a: np.ascontiguousarray(a, "f4")
    ptr = lambda a: a.ctypes.data_as(ctypes.c_void_p)
    if water:
        y0, dy, hull = water
        hull = f4(hull)
        _lib.water(len(hull), ctypes.c_float(y0), ctypes.c_float(dy), ptr(hull))
    else:
        _lib.water(0, ctypes.c_float(0), ctypes.c_float(1), None)
    data = [f4(scene[k]) for k in "pntbu"]
    index, which, camera, light = np.ascontiguousarray(scene["i"], "i4"), np.ascontiguousarray(scene["m"], "i4"), f4(camera), f4(light)
    _lib.begin(len(which), *[ptr(a) for a in data], ptr(index), ptr(which), scene["mats"], ptr(camera), ptr(light), width, height, spp)
    out = np.zeros((height, width, 4), "f4")
    with ThreadPoolExecutor(os.cpu_count() or 4) as pool:   # ctypes lets go of Python's lock, so rows really run side by side
        list(pool.map(lambda y: _lib.row(y, ptr(out[y])), range(height)))
    _lib.done()
    return out
