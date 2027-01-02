"""Backdrops and small copies of the renders, for embedding in the PDFs."""
import hashlib

import numpy as np
from PIL import Image

from common import CACHE, DATA, load_json, picture_path, wide_path

SMALL = CACHE / "pictures"
SOURCE = {}                 # file URI -> fingerprint of the render behind it, used to skip PDFs that would not change
TANK_TILE = 10.4            # metres across a normal tile of the tank board, the same for every tank
LAND, WATER = ((122, 124, 120), (152, 147, 134)), ((78, 102, 108), (104, 128, 130))


def smaller(im, share):
    """The render at a share of its size in the same frame, standing a little below the middle. The shadow is faded where the render cut it off."""
    w, h = im.size
    a = np.asarray(im).astype(float)
    x, y = np.arange(w), np.arange(h)[:, None]
    edge = np.clip(np.minimum(np.minimum(x, w - 1 - x) / (.12 * w), np.minimum(y, h - 1 - y) / (.12 * h)), 0, 1)
    shadow = a[..., :3].sum(2) == 0
    a[..., 3] = np.where(shadow, a[..., 3] * edge, a[..., 3])
    small = Image.fromarray(a.astype("u1")).resize((round(w * share), round(h * share)), Image.LANCZOS)
    out = Image.new("RGBA", (w, h))
    out.paste(small, ((w - small.width) // 2, max(0, round((h - small.height) * .62)) if share < 1 else (h - small.height) // 2))
    return out


def backdrop(path, water=False, share=1, crop=None):
    """The transparent render on a plain gradient, blue-green for anything that is cut off at the waterline.
    crop: the part to show, as left, top, right and bottom in shares of the picture."""
    im = Image.open(path).convert("RGBA")
    w, h = im.size
    if crop:
        im = im.crop([round(c * s) for c, s in zip(crop, (w, h, w, h))]).resize((w, h), Image.LANCZOS)
    if share != 1:
        im = smaller(im, share)
    top, bottom = WATER if water else LAND
    g = np.linspace(0, 1, h)[:, None, None]
    c = np.array(top) * (1 - g) + np.array(bottom) * g
    back = Image.fromarray(np.broadcast_to(c, (h, w, 3)).astype("u1")).convert("RGBA")
    back.alpha_composite(im)
    return back.convert("RGB")


def stash(im, name, source, variant, quality=88):
    SMALL.mkdir(parents=True, exist_ok=True)
    out = SMALL / name
    im.save(out, quality=quality)
    SOURCE[out.as_uri()] = hashlib.sha1(source.read_bytes()).hexdigest() + variant
    return out.as_uri()


def board_picture(item, wide=False, to_scale=False):
    """Fills its tile exactly: renders are made in the tile's shape. to_scale: every tank at the same scale, from data/sizes.json."""
    share = 1
    if to_scale:
        tile = TANK_TILE
        if wide:                                            # a wide tile is as high as the others
            tile *= item["wide"]["width"] / item["wide"]["height"] * item["height"] / item["width"]
        share = round(load_json(DATA / "sizes.json")[item["slug"]]["wide" if wide else "picture"] / tile, 3)
    if item.get("removed"):                                 # not in the game any more: the wiki's photo
        src = DATA / item["photo"]
        im = Image.open(src).convert("RGB")
    else:
        src = wide_path(item) if wide else picture_path(item)
        im = backdrop(src, item.get("water"), share, item.get("crop"))
    im.thumbnail((1300, 1300), Image.LANCZOS)
    return stash(im, f"{item['slug']}{'-wide' if wide else ''}{'-scale' if to_scale else ''}.jpg", src,
                 "board" + str(bool(item.get("water"))) + (f" {share}" if share != 1 else "") + (f" {item['crop']}" if item.get("crop") else "")), im.width / im.height


def guide_picture(item):
    """The same picture, with wide ones extended up and down so they fill the picture box."""
    im = backdrop(picture_path(item), item.get("water"), crop=item.get("crop"))
    w, h = im.size
    if w / h > 1.45:
        tall = round(w / 1.36)
        out, top, ends = Image.new("RGB", (w, tall)), (tall - h) // 2, []
        for y in (0, h - 1):                                # plain backdrop colour of the first and last rows
            row = sorted(im.crop((0, y, w, y + 1)).getdata(), key=sum)
            ends.append(row[int(w * .8)])
        out.paste(ends[0], (0, 0, w, top))
        out.paste(ends[1], (0, top, w, tall))
        fade, mask = round(h * .09), Image.new("L", (w, h), 255)   # soften shadows that run off the picture
        for i in range(fade):
            mask.paste(round(255 * i / fade), (0, h - 1 - i, w, h - i))
        out.paste(im, (0, top), mask)
        im = out
    im.thumbnail((900, 900), Image.LANCZOS)
    return stash(im, f"guide-{item['slug']}.jpg", picture_path(item), "guide" + str(bool(item.get("water"))) + (f" {item['crop']}" if item.get("crop") else ""))
