"""Packages, meshes, textures and materials by Unreal reference. Remembers every file it touched, so an item can be
rendered again only when one of its own files changed."""
import io
import struct

import numpy as np
from PIL import Image

from ue4 import Pkg, R, skelmesh, statmesh

DXGI = {"PF_DXT1": 71, "PF_DXT5": 77, "PF_BC5": 83, "PF_BC4": 80, "PF_BC7": 98}


class Assets:
    def __init__(self, pak):
        self.pak, self.used, self.cache = pak, {}, {}

    def start(self):
        """Forget everything, before the next item."""
        self.used, self.cache = {}, {}

    def once(self, kind, ref, make):
        key = (kind, ref.split(".")[0].lower())
        if key not in self.cache:
            self.cache[key] = make()
        return self.cache[key]

    def has(self, ref):
        return self.pak.name(ref) is not None

    def pkg(self, ref):
        ref = ref.split(".")[0]
        self.used[ref] = self.pak.sha(ref)
        return self.once("pkg", ref, lambda: Pkg(self.pak.read(ref), ref))

    def mesh(self, ref):
        def make():
            k = self.pkg(ref)
            return (skelmesh if any(k.cls(e) == "SkeletalMesh" for e in k.exports) else statmesh)(k)
        return self.once("mesh", ref, make)

    def table(self, name):
        """Rows of one of the game's data tables: {code name: values}."""
        k = self.pkg("/Game/Blueprints/Data/" + name)
        e = next(x for x in k.exports if "DataTable" in k.cls(x))
        _, r = k.export(e)
        if r.i():
            r.p += 16
        return {k.nm(r): k.props(r) for _ in range(r.i())}

    def texture(self, ref):
        return self.once("texture", ref, lambda: self._texture(self.pkg(ref)))

    def _texture(self, k):
        e = next(x for x in k.exports if k.cls(x) == "Texture2D")
        _, r = k.export(e)
        if r.i():
            r.p += 16
        r.p += 4
        r.i(), k.nm(r), r.u("q")
        w, h, _ = r.u("iii")
        pf = r.fs()
        r.i()
        mips = []
        for _ in range(r.i()):
            r.i()
            flags, _, size, off = r.u("IIIq")
            at = r.p
            if flags & 0x40 or not flags & 1:
                r.p += size
            mips.append((flags, size, off, at))
            r.p += 12
        flags, size, off, at = mips[0]
        if flags & 0x40 or not flags & 1:
            data = k.b[at:at + size]
        else:                                               # mips stored at the end of the file
            total = max(o + n for f, n, o, _ in mips if f & 1 and not f & 0x40)
            start = len(k.b) - 4 - total
            data = k.b[start + off:start + off + size]
        if pf == "PF_B8G8R8A8":
            return np.frombuffer(data, "u1").reshape(h, w, 4)[..., [2, 1, 0, 3]], pf
        if pf == "PF_G8":
            return np.repeat(np.frombuffer(data, "u1").reshape(h, w, 1), 4, 2), pf
        dds = (b"DDS " + struct.pack("<7I", 124, 0x1007, h, w, 0, 0, 1) + b"\0" * 44 + struct.pack("<II4s5I", 32, 4, b"DX10", 0, 0, 0, 0, 0)
               + struct.pack("<5I", 0x1000, 0, 0, 0, 0) + struct.pack("<5I", DXGI[pf], 3, 0, 1, 0))
        return np.asarray(Image.open(io.BytesIO(dds + data)).convert("RGBA")), pf

    def material(self, ref):
        """Material parameters, resolved through the chain of parents."""
        out, seen = {"tex": {}, "sc": {}, "vec": {}}, 0
        while ref and seen < 8:
            seen += 1
            if not self.has(ref):
                self.used[ref.split(".")[0]] = ""
                break
            k = self.pkg(ref)
            e = next((x for x in k.exports if "Material" in k.cls(x)), None)
            if e is None or k.cls(e) != "MaterialInstanceConstant":
                break
            p = k.export(e)[0]
            for a, b in (("TextureParameterValues", "tex"), ("ScalarParameterValues", "sc"), ("VectorParameterValues", "vec")):
                for v in p.get(a, []):
                    out[b].setdefault(v["ParameterInfo"]["Name"], v["ParameterValue"])
            for q, v in (p.get("BasePropertyOverrides") or {}).items():
                out.setdefault(q, v)
            ref = p.get("Parent")
        return out
