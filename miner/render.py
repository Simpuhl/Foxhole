"""Builds a scene from game meshes and turns it into a picture with a transparent background."""
import ctypes

import numpy as np
from PIL import Image

from raytracer import Mat, trace
from vehicles import quat


def solid(rgb):
    x = np.full((4, 4, 4), 255, "u1")
    x[..., :3] = rgb
    return x


GREY, GLASS, GLASS_ROUGHNESS = solid((110, 110, 110)), solid((30, 44, 52)), solid((0, 40, 0))


def colour(v):
    return solid([int(255 * min(1, max(0, c)) ** (1 / 2.2)) for c in v[:3]])


def posed(k, ops):
    """Move bones and everything attached to them. ops: (bone, 'rot', degrees about X) or (bone, 'move', (x, y, z))."""
    names, parent, world = [b[0] for b in k["bones"]], [b[1] for b in k["bones"]], []
    for i, p in enumerate(k["pose"]):
        rot, at = quat(p[:4]), np.array(p[4:7])
        world.append((rot, at) if parent[i] < 0 else (world[parent[i]][0] @ rot, world[parent[i]][0] @ at + world[parent[i]][1]))

    def under(j, bone):
        while j >= 0 and j != bone:
            j = parent[j]
        return j == bone

    move = np.tile(np.eye(4), (len(names), 1, 1))
    for bone, kind, value in ops:
        i, t = names.index(bone), np.eye(4)
        if kind == "rot":
            a = np.radians(value)
            rot = np.array([[1, 0, 0], [0, np.cos(a), -np.sin(a)], [0, np.sin(a), np.cos(a)]])
            pivot = (move[i] @ np.r_[world[i][1], 1])[:3]
            t[:3, :3], t[:3, 3] = rot, pivot - rot @ pivot
        else:
            t[:3, 3] = value
        for j in range(len(names)):
            if under(j, i):
                move[j] = t @ move[j]
    index, weight = k["sw"]
    bones = np.zeros_like(index)
    for s in k["secs"]:
        table, a, b = np.array(list(s["bm"]) + [0] * 256), s["bv"], s["bv"] + s["nv"]
        bones[a:b] = table[index[a:b]]
    m = (move[bones] * weight[..., None, None]).sum(1) / np.maximum(weight.sum(1), 1e-6)[:, None, None]
    out = dict(k)
    out["pos"] = np.einsum("nij,nj->ni", m[:, :3, :3], k["pos"]) + m[:, :3, 3]
    for a in ("nrm", "tan"):
        out[a] = np.einsum("nij,nj->ni", m[:, :3, :3], k[a])
    return out


def build_scene(assets, parts):
    """Meshes, offsets and materials in one pile of triangles. Y is flipped to leave Unreal's left-handed space."""
    acc, mats, keep, base, missing = {k: [] for k in "pntbuim"}, [], [], 0, []
    flip = np.array([1, -1, 1.0])
    for ref, at, yaw, override, pose in parts:
        k = assets.mesh(ref)
        if pose:
            k = posed(k, pose)
        a = np.radians(yaw)
        rot = np.array([[np.cos(a), np.sin(a), 0], [-np.sin(a), np.cos(a), 0], [0, 0, 1]])
        p, n, t = k["pos"] @ rot + np.array(at), k["nrm"] @ rot, k["tan"] @ rot
        for key, x in zip("pntb", (p, n, t, np.cross(n, t) * k["bin"][:, None])):
            acc[key].append(x * flip)
        acc["u"].append(k["uv"])
        for s in k["secs"]:
            acc["i"].append(k["idx"][s["base"]:s["base"] + 3 * s["tris"]] + base)
            acc["m"].append(np.full(s["tris"], len(mats)))
            ref_ = (override[s["mat"]] if s["mat"] < len(override) and override[s["mat"]] else None) or k["mats"][s["mat"]][1]
            m = assets.material(ref_) if ref_ else {"tex": {}}
            glass, images = "Glass" in str(ref_), []
            for key in ("Albedo", "RoughnessUVTexture", "Normal"):
                try:
                    x, pf = assets.texture(m["tex"][key])
                    x = np.ascontiguousarray(x)
                except (KeyError, FileNotFoundError) as e:
                    if isinstance(e, FileNotFoundError) or key == "Albedo" and not glass and not m.get("vec", {}).get("Color"):
                        missing.append(f"{key} of {ref_}")
                    tint, pf = m.get("vec", {}).get("Color"), ""
                    x = (GLASS if glass else colour(tint) if tint else GREY) if key == "Albedo" else GLASS_ROUGHNESS if glass and key[0] == "R" else None
                images.append((x, pf))
            keep += images
            ptr = lambda x: x.ctypes.data if x is not None else None
            size = lambda x: (x.shape[1], x.shape[0]) if x is not None else (0, 0)
            cut = m.get("OpacityMaskClipValue", .333) if images[0][1] == "PF_DXT5" and "Masked" in str(m.get("BlendMode")) else 0
            mats.append(Mat(*[ptr(x) for x, _ in images], *[v for x, _ in images for v in size(x)], cut, 1, (ctypes.c_float * 3)(1, 1, 1)))
        base += len(p)
    out = {k: np.concatenate(v) for k, v in acc.items()}
    out.update(mats=(Mat * len(mats))(*mats), keep=keep, missing=sorted(set(missing)))
    return out


def waterline(used, level, slices=400):
    """Where the hull cuts the water, as one x range per slice along its length."""
    z, flat = used[:, :, 2], used.reshape(-1, 3)
    y0, y1 = flat[:, 1].min(), flat[:, 1].max()
    dy, out = (y1 - y0) / slices, np.tile(np.array([1e9, -1e9]), (slices, 1))
    for t in used[(z.min(1) <= level) & (z.max(1) >= level)]:
        cut = []
        for a, b in ((0, 1), (1, 2), (2, 0)):
            da, db = t[a, 2] - level, t[b, 2] - level
            if da * db <= 0 and da != db:
                cut.append(t[a] + (t[b] - t[a]) * da / (da - db))
        if len(cut) < 2:
            continue
        g = np.array(cut)[:, :2]
        g = g[g[:, 1].argsort()]
        for i in range(max(int((g[0, 1] - y0) / dy), 0), min(int((g[-1, 1] - y0) / dy), slices - 1) + 1):
            f = np.clip(((i + .5) * dy + y0 - g[0, 1]) / max(g[-1, 1] - g[0, 1], 1e-6), 0, 1)
            x = g[0, 0] + (g[-1, 0] - g[0, 0]) * f
            out[i] = min(out[i, 0], x), max(out[i, 1], x)
    return y0, dy, out


def outline(assets, parts):
    """Only the points of a model, without materials: enough to measure it."""
    out = []
    for ref, at, yaw, _, pose in parts:
        k = assets.mesh(ref)
        if pose:
            k = posed(k, pose)
        a = np.radians(yaw)
        rot = np.array([[np.cos(a), np.sin(a), 0], [-np.sin(a), np.cos(a), 0], [0, 0, 1]])
        out.append((k["pos"][np.unique(k["idx"])] @ rot + np.array(at)) * np.array([1, -1, 1.0]))
    return np.concatenate(out)


def fit(used, yaw, width, height, pitch=28, fov=14, pad=1.06):
    """The camera that fits these points to the frame. 2 * half * aspect * dist is the width of the frame in centimetres."""
    y, q = np.radians([yaw, pitch])
    f = -np.array([np.cos(q) * np.sin(y), np.cos(q) * np.cos(y), np.sin(q)])
    r = np.cross(f, [0, 0, 1])
    r /= np.linalg.norm(r)
    u, half, aspect = np.cross(r, f), np.tan(np.radians(fov / 2)), width / height
    centre, dist = (used.min(0) + used.max(0)) / 2, 2000
    for _ in range(30):
        d = used - (centre - f * dist)
        z = d @ f
        x, v = d @ r / z / half / aspect, d @ u / z / half
        centre = centre + r * (x.min() + x.max()) / 2 * half * aspect * dist + u * (v.min() + v.max()) / 2 * half * dist
        dist *= max((x.max() - x.min()) / 2, (v.max() - v.min()) / 2) * pad
    return f, r, u, half, aspect, centre, dist


def shoot(scene, yaw, width, height, spp, water=None, lift=2.3):
    """Camera that fits the model to the frame, a sun, a rim light and a soft sky."""
    used, wet = scene["p"][scene["i"]].reshape(-1, 3, 3), None
    if water is not None:
        wet = waterline(used, water)
        used = used.reshape(-1, 3)
        used = used[used[:, 2] >= water - 1]
    used = used.reshape(-1, 3)
    f, r, u, half, aspect, centre, dist = fit(used, yaw, width, height)
    ground = used[:, 2].min() if water is None else water
    camera = np.r_[centre - f * dist, f, r, u, half, ground]
    level = np.array([f[0], f[1], 0])
    sun, rim = -r * .75 + np.array([0, 0, 1.05]) - level * .55, r * .8 + np.array([0, 0, .55]) + level * .5
    light = np.r_[sun, [3.4, 3.2, 2.9], [.75, .85, 1.0], [.85, .87, .9], [.28, .27, .25], rim, [1.6, 1.75, 2.0], lift]
    out = trace(scene, camera, light, width, height, spp, wet)
    alpha = np.clip(out[..., 3:], 0, 1)
    x = out[..., :3] / np.maximum(alpha, 1e-4)
    x = np.clip(x * (2.51 * x + .03) / (x * (2.43 * x + .59) + .14), 0, 1)
    x = np.where(x <= .0031308, 12.92 * x, 1.055 * np.power(np.maximum(x, 1e-9), 1 / 2.4) - .055)
    return Image.fromarray((np.concatenate([x, alpha], 2) * 255 + .5).astype("u1"))


def grade(im):
    """Darker, softer and a little warmer, to match in-game photos."""
    raw = np.asarray(im.convert("RGBA"))
    a = raw.astype(float)
    p = 16 + .625 * a[..., :3]
    light = (p @ [.2126, .7152, .0722])[..., None]
    a[..., :3] = np.clip((light + (p - light) * 1.02) * np.array([1.04, 1.0, .93]), 0, 255)
    a[..., :3][(raw[..., 3] < 250) & (raw[..., :3].sum(2, dtype=int) == 0)] = 0      # keep shadows black
    return Image.fromarray((a + .5).astype("u1"))


def same_picture(a, b, block=8):
    """True when two renders differ only by sampling noise, so an unchanged vehicle does not create a new file.
    Compares averages of small blocks: noise cancels out there, a new part or paint job does not."""
    if a.size != b.size:
        return False
    w, h = a.width // block * block, a.height // block * block

    def blocks(im):
        x = np.asarray(im.convert("RGBA"))[:h, :w].astype(float)
        x[..., :3] *= x[..., 3:] / 255
        return x.reshape(h // block, block, w // block, block, 4).mean((1, 3))

    d = np.abs(blocks(a) - blocks(b)).max(2)
    return bool((d > 12).sum() < 3)
