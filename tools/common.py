"""Paths, names and the roster, shared by the miner and the tools."""
import json
import re
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA, CACHE, RENDERS = ROOT / "data", ROOT / ".cache", ROOT / "renders"
KINDS = {"tanks": "Tanks", "vehicles": "Vehicles", "guns": "Guns and artillery", "planes": "Planes", "ships": "Ships"}
FACTIONS = {"War": ("warden", "Warden"), "Col": ("colonial", "Colonial"), "Both": ("neutral", "Neutral")}


def load_json(path, default=None):
    return json.loads(Path(path).read_text(encoding="utf-8")) if Path(path).exists() else default


def save_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


def load_roster():
    return load_json(DATA / "roster.json")


def save_roster(items):
    save_json(DATA / "roster.json", items)


def slugify(name):
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def file_name(name):
    """The wiki page's name without the characters that files or wikis dislike. Public links use these names."""
    name = name.replace("&", "and").replace("/", "-").replace("u\u0308", "ü")
    name = re.sub(r"[“”\"'’,]", "", name)
    return re.sub(r"\s+", " ", re.sub(r"[^\w .\-]", "", name)).strip()


def picture_path(item):
    return RENDERS / item["kind"] / f"{file_name(item['name'])}.png"


def wide_path(item):
    return DATA / "wide" / f"{item['slug']}.png"
