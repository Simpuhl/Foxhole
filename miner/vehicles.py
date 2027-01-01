"""Works out which meshes make up a vehicle by reading its blueprint, and lists every vehicle the game has."""
import os
import re

import numpy as np

# Cranes, ramps and doors are stored fully extended. These poses fold them: bone, rotate (degrees) or move (x, y, z).
SHIP_CRANE = [f"ShipCraneArm{i}" for i in range(2, 8)]
POSES = {
    "SK_Crane": [(f"crane_armSegment_0{i}", "move", (0, -400 if i < 4 else -340, 0)) for i in (1, 2, 3, 4)] + [("crane_base", "rot", 38)],
    "SK_LargeCrane": [(f"Arm_Part{i}", "move", (0, -330, 0)) for i in (2, 3, 4, 5)] + [("Arm_Pivot", "rot", 25)],
    "SK_ShipCrane": [(b, "move", (0, -555, 0)) for b in SHIP_CRANE[:5]],
    "SK_ShipCraneSmallW": [(b, "move", (0, -340, 0)) for b in SHIP_CRANE] + [("ShipCraneArm1", "rot", 50)],
    "SK_LandingShipC": [("Ramp", "rot", 84)], "SK_LandingShipW": [("Ramp", "rot", 84)],
    "SK_Barge_03": [("frontDoor_extension01", "move", (0, -6, -250)), ("frontDoor_extension02", "move", (0, -6, -245))],
}
CRANE_YAW = {"CraneMesh": 180, "CraneMesh0": -90, "CraneMesh1": 90}
FACTIONS = {"EFactionId::Wardens": "War", "EFactionId::Colonials": "Col"}


def quat(q):
    x, y, z, w = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


class Blueprints:
    def __init__(self, assets):
        self.a = assets
        self.all = {}
        for low, name in assets.pak.refs.items():
            base = os.path.basename(low)
            if base.startswith("bp") and ("/vehicles/" in low or "/structures/emplacements/" in low):
                self.all[base] = "/Game/" + name[12:-7]

    def ref(self, code):
        ref = self.all.get("bp" + code.lower())
        if not ref:
            raise LookupError(f"The game no longer has a blueprint called BP{code}")
        return ref

    def load(self, ref):
        return self.a.once("bp", ref, lambda: self._load(ref))

    def _load(self, ref):
        k = self.a.pkg(ref)
        out = {"native": {}, "tmpl": {}, "nodes": [], "parent": None, "defaults": {}}
        cls = next((e for e in k.exports if "GeneratedClass" in k.cls(e)), None)
        for e in k.exports:
            c, outer = k.cls(e), k.exports[e["outer"] - 1]["name"] if e["outer"] > 0 else ""
            if e["name"].startswith("Default__") and e["outer"] == 0:
                out["defaults"] = k.export(e)[0]
            elif c == "SCS_Node" or c.endswith("Component"):
                try:
                    p = k.export(e)[0]
                except Exception as x:
                    p = {"err": repr(x)}
                if c == "SCS_Node":
                    out["nodes"].append((e["name"], p))
                elif outer.startswith("Default__"):
                    out["native"][e["name"]] = (c, p)
                else:
                    out["tmpl"][e["name"]] = (c, p)
        parent = k.ref(cls["sup"]) if cls and cls["sup"] else None
        if parent and parent.startswith("/Game/"):
            out["parent"] = parent.split(".")[0]
        return out

    def chain(self, ref):
        """The blueprint and its parents, oldest first, so that a child's values win."""
        out = []
        while ref and self.a.has(ref):
            out.append(self.load(ref))
            ref = out[-1]["parent"]
        return out[::-1]

    def defaults(self, ref):
        out = {}
        for b in self.chain(ref):
            out.update(b["defaults"])
        return out

    def components(self, ref):
        """name -> properties and socket, merged through the class chain."""
        comp = {}
        for b in self.chain(ref):
            for n, (_, p) in b["native"].items():
                comp.setdefault(n, {"p": {}, "sock": None})["p"].update(p)
            used = set()
            for _, p in b["nodes"]:
                t = (p.get("ComponentTemplate") or "").split(".")[-1]
                used.add(t)
                comp[t.replace("_GEN_VARIABLE", "")] = {"p": dict(b["tmpl"].get(t, ("", {}))[1]), "sock": p.get("AttachToName")}
            for t, (_, p) in b["tmpl"].items():
                n = t.replace("_GEN_VARIABLE", "")
                if t not in used and n in comp:
                    comp[n]["p"].update(p)
        return comp

    def socket(self, root, name):
        k, world = self.a.mesh(root), []
        for (_, parent), t in zip(k["bones"], k["pose"]):
            rot, at = quat(t[:4]), np.array(t[4:7])
            world.append((rot, at) if parent < 0 else (world[parent][0] @ rot, world[parent][0] @ at + world[parent][1]))
        bones = [b[0] for b in k["bones"]]
        if name in bones:
            return world[bones.index(name)][1]
        for pkg in (k["pkg"], self.a.pkg(k["props"]["Skeleton"])):
            for e in pkg.exports:
                if "Socket" in pkg.cls(e):
                    q = pkg.export(e)[0]
                    if q.get("SocketName") == name and q.get("BoneName") in bones:
                        rot, at = world[bones.index(q["BoneName"])]
                        return rot @ np.array(q.get("RelativeLocation", (0, 0, 0))) + at
        print("   no socket", root, name)
        return np.zeros(3)

    def parts(self, item):
        """Meshes of one roster item: (mesh, offset, yaw, override materials, pose)."""
        if item.get("parts"):                               # listed by hand in data/roster.json
            return [(p["mesh"], tuple(p.get("at", (0, 0, 0))), p.get("yaw", 0), [], None) for p in item["parts"]]
        comp, out = self.components(self.ref(item["code"])), []
        by_socket = item["kind"] == "vehicles"
        root = comp["CharacterMesh0"]["p"]["SkeletalMesh"]
        for name, c in comp.items():
            p = c["p"]
            skel = p.get("SkeletalMesh")
            if by_socket:
                mesh = skel or p.get("StaticMesh")
                if not mesh or p.get("bVisible") is False or re.search("Headlight|Collision|Volume|Destroyed|Region|Water$|Ammo|Payload|Interior", mesh + name):
                    continue
                at, yaw = np.zeros(3), 0
                if name != "CharacterMesh0" and not skel:
                    at = self.socket(root, c["sock"]) + np.array(p.get("RelativeLocation") or (0, 0, 0))
            else:
                mesh = skel or (p.get("StaticMesh") if name == "RoofMesh" else None)
                if not mesh or p.get("bVisible") is False or re.search("Engine|Lever", mesh.split(".")[-1]):
                    continue
                at, yaw = (0, 0, 0), 0
                if "Crane" in name:
                    at, yaw = p.get("RelativeLocation") or (0, 0, 0), CRANE_YAW.get(name, 0)
                elif "Catapult" in name:
                    at, yaw = p.get("RelativeLocation") or (0, 0, 0), (p.get("RelativeRotation") or (0, 0, 0))[1]
            out.append((mesh.split(".")[0], tuple(at), yaw, p.get("OverrideMaterials") or [], POSES.get(mesh.split(".")[-1])))
        return out

    def vehicles(self):
        """Every vehicle and gun the game defines: the blueprints that set their own code name and have a display name."""
        out = {}
        for ref in self.all.values():
            own = self.load(ref)["defaults"]
            code = own.get("CodeName")
            if not code or code == "None":
                continue
            d = self.defaults(ref)
            if d.get("DisplayName") and d["DisplayName"] != "TBD" and (own.get("FactionVariant") or "Health" in d or "VehicleProfileType" in d):
                out[code.lower()] = {"code": code, "name": d["DisplayName"], "type": d.get("ChassisName") or "", "faction": FACTIONS.get(d.get("FactionVariant"), "Both"),
                                     "profile": str(d.get("VehicleProfileType", "")).split("::")[-1],
                                     "movement": str(d.get("VehicleMovementProfileType", "")).split("::")[-1], "blueprint": ref}
        return out
