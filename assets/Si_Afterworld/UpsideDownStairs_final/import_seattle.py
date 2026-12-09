# THE ESCAPE - bring the two Seattle USD worlds from  <scene folder>/seattle/  into the main file.
#   real Seattle    -> /World/Worlds/RealSeattle/Content
#   broken Seattle  -> /World/Worlds/BrokenSeattle/Content
# They come in as REFERENCES (the Seattle files stay separate and keep working on their own; edit them there).
# Run setup_worlds.py first (it makes /World/Worlds/RealSeattle and BrokenSeattle).
#
#   exec(open(r"<scene folder>/import_seattle.py").read())
# 1st run: lists every USD file found in seattle/ and picks the two by name (collapse/quake/broken -> broken).
# If it picked the wrong ones, write the right file names into REAL_FILE / BROKEN_FILE below and run again.
import os
import omni.usd
from pxr import Usd, UsdGeom, Sdf

REAL_FILE = ""          # e.g. "layers/Seattle_Real.usda"      (relative to the seattle folder) - "" = pick automatically
BROKEN_FILE = ""        # e.g. "layers/Seattle_Collapse.usda"
BROKEN_WORDS = ("collapse", "broken", "quake", "destroy", "damage", "ruin", "after")

stage = omni.usd.get_context().get_stage()
root = stage.GetRootLayer()
F = os.path.dirname(root.realPath).replace("\\", "/") + "/"
SEA = F + "seattle/"
if not os.path.isdir(SEA): raise RuntimeError("no seattle folder next to the main file: " + SEA)
for w in ("RealSeattle", "BrokenSeattle"):
    if not stage.GetPrimAtPath("/World/Worlds/%s/Content" % w): raise RuntimeError("run setup_worlds.py first")

# ---- 1) what is in the seattle folder
found = []
for d, dirs, files in os.walk(SEA):
    dirs[:] = [x for x in dirs if not x.startswith(".")]
    for f in files:
        if f.lower().endswith((".usd", ".usda", ".usdc", ".usdz")):
            p = os.path.join(d, f).replace("\\", "/")
            found.append(p)
print("Seattle: %d USD files in %s" % (len(found), SEA))
info = {}
for p in found:
    rel = p[len(SEA):]
    try:
        lay = Sdf.Layer.FindOrOpen(p)
        roots = [s.name for s in lay.rootPrims]
        cesium = any(("Cesium" in (s.typeName or "")) or s.name.startswith("Cesium") for s in lay.rootPrims)
        info[p] = (lay.defaultPrim, roots, cesium)
        print("  %-60s %8.1f MB  default=%s  roots=%s%s" % (rel, os.path.getsize(p) / 1e6, lay.defaultPrim or "-", roots[:6],
                                                           "  [CESIUM]" if cesium else ""))
    except Exception as e:
        print("  %-60s could not open: %s" % (rel, e))
if not found: raise RuntimeError("no .usd / .usda / .usdc in the seattle folder")

# ---- 2) pick the two files
def pick(want_broken):
    cands = [p for p in found if p in info and any(k in os.path.basename(p).lower() for k in BROKEN_WORDS) == want_broken]
    cands.sort(key=lambda p: (-("seattle" in p.lower()), len(info[p][1]) == 0, -os.path.getsize(p)))
    return cands[0] if cands else None
real = SEA + REAL_FILE if REAL_FILE else pick(False)
broken = SEA + BROKEN_FILE if BROKEN_FILE else pick(True)
print("Seattle: REAL   ->", real)
print("Seattle: BROKEN ->", broken)

# ---- 3) reference them (every top-level prim of the file, so nothing is left out)
stage.SetEditTarget(Usd.EditTarget(root))
def bring(path, world):
    if not path: print("Seattle: no file for", world); return
    content = "/World/Worlds/%s/Content/FromSeattleFolder" % world              # only this holder is replaced on re-run
    if stage.GetPrimAtPath(content): stage.RemovePrim(content)
    UsdGeom.Xform.Define(stage, content)
    rel = "./" + os.path.relpath(path, F).replace("\\", "/")
    dp, roots, cesium = info.get(path, (None, [], False))
    if dp:
        p = stage.DefinePrim(content + "/" + dp, "Xform"); p.GetReferences().AddReference(rel)
        brought = [dp]
    else:
        brought = []
        for r in roots:
            p = stage.DefinePrim(content + "/" + r, "Xform"); p.GetReferences().AddReference(rel, Sdf.Path("/" + r)); brought.append(r)
    print("Seattle: %s <- %s  (%s)" % (world, rel, ", ".join(brought)))
    if cesium:
        print("   NOTE: this file has Cesium prims. Check the city really appears under %s and moved with it." % world)
bring(real, "RealSeattle")
bring(broken, "BrokenSeattle")
root.Save()
print("Seattle: done - select /World/Worlds/RealSeattle or BrokenSeattle and press F to look at it. Then Ctrl+S.")
