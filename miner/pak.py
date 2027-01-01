"""Read-only access to Foxhole's game archive (War-WindowsNoEditor.pak: UE4 pak version 8, not encrypted, not compressed)."""
import hashlib
import os
import re
import struct
import sys
import zlib
from pathlib import Path

PAK = Path("War/Content/Paks/War-WindowsNoEditor.pak")
APP_ID = "505460"
PLACES = [r"C:\Program Files (x86)\Steam\steamapps\common\Foxhole", r"D:\SteamLibrary\steamapps\common\Foxhole",
          r"E:\SteamLibrary\steamapps\common\Foxhole", "~/mnt/Foxhole"]       # the last one is Claude's view of a connected folder


def find_game(folder=None):
    for place in [folder] if folder else [os.environ.get("FOXHOLE_GAME"), *PLACES]:
        if place and (Path(place).expanduser() / PAK).is_file():
            return Path(place).expanduser()
    raise SystemExit("Foxhole was not found. Pass its folder with --game (run.ps1: -Game), or set FOXHOLE_GAME.")


class Pak:
    def __init__(self, game):
        self.path = Path(game) / PAK
        self.file = open(self.path, "rb")
        size = self.path.stat().st_size
        self.file.seek(size - 300)
        tail = self.file.read()
        at = tail.rfind(struct.pack("<I", 0x5A6F12E1))
        if at < 0:
            raise SystemExit("This pak has no index that can be read. The pak format may have changed: see docs/how-it-works.md.")
        self.version, self.index_at, self.index_size = struct.unpack("<IQQ", tail[at + 4:at + 24])
        self.id = tail[at + 24:at + 44].hex()[:12]          # hash of the index: changes with every game update
        if tail[at - 1]:
            raise SystemExit("The pak index is encrypted now. Stop here: this project only reads unencrypted files.")
        m = Path(game).parent.parent / f"appmanifest_{APP_ID}.acf"
        try:
            self.steam_build = re.search(r'"buildid"\s+"(\d+)"', m.read_text(encoding="utf-8", errors="replace"))[1]
        except (OSError, TypeError):
            self.steam_build = ""                          # the Steam folder is not readable from Claude's sandbox

    def open_index(self):
        self.file.seek(self.index_at)
        b, p = self.file.read(self.index_size), 0
        if hashlib.sha1(b).hexdigest()[:12] != self.id:
            raise SystemExit("The pak index is damaged or Steam is still updating the game. Try again when it has finished.")

        def text():
            nonlocal p
            n, = struct.unpack_from("<i", b, p)
            p += 4
            if n < 0:
                s, p = b[p:p - 2 * n - 2].decode("utf-16le"), p - 2 * n
            else:
                s, p = b[p:p + max(n - 1, 0)].decode("latin1"), p + n
            return s

        text()                                              # mount point
        count, = struct.unpack_from("<i", b, p)
        p += 4
        self.entries = {}
        for _ in range(count):
            name = text()
            at, size, full, method = struct.unpack_from("<qqqI", b, p)
            sha, p, blocks = b[p + 28:p + 48].hex(), p + 48, []
            if method:
                n, = struct.unpack_from("<I", b, p)
                blocks = [struct.unpack_from("<qq", b, p + 4 + 16 * i) for i in range(n)]
                p += 4 + 16 * n
            self.entries[name] = (at, size, method, blocks, b[p], sha)
            p += 5
        # Unreal reference (/Game/...) in lower case -> file name in the pak
        self.refs = {"/game/" + n[12:-7].lower(): n for n in self.entries if n.startswith("War/Content/") and n.endswith(".uasset")}
        return self

    def name(self, ref):
        return self.refs.get(ref.split(".")[0].lower())

    def sha(self, ref):
        """The pak's own fingerprint of a file, or '' when it is not there."""
        n = self.name(ref)
        return self.entries[n][5] if n else ""

    def read(self, ref):
        n = self.name(ref)
        if not n:
            raise FileNotFoundError(ref)
        at, size, method, blocks, encrypted, _ = self.entries[n]
        if encrypted:
            raise ValueError(f"{n} is encrypted")
        head = 28 + 20 + (4 + 16 * len(blocks) if method else 0) + 5
        if not method:
            self.file.seek(at + head)
            return self.file.read(size)
        out = b""
        for a, z in blocks:
            self.file.seek(at + a)
            out += zlib.decompress(self.file.read(z - a))
        return out
