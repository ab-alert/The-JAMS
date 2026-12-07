# THE ESCAPE - traffic does not move even when scrubbing the timeline.
# Most likely cause: a STRONGER layer (e.g. the main .usda after layers were dragged/merged and saved) now holds a single
# fixed value for the cars' positions, and in USD that fixed value beats the keyframes stored in the weaker layers.
# This script (1) reports every moving instancer / animated transform and which layer wins, and (2) removes only those
# fixed "frozen" values so the keyframes underneath play again. Every layer it changes is first copied to *_backup.usda.
#   exec(open(r"<scene folder>/fix_anim.py").read())
import os, shutil
import omni.usd
from pxr import Usd, UsdGeom, Sdf

stage = omni.usd.get_context().get_stage()
ATTRS = ("positions", "orientations", "scales", "protoIndices", "velocities", "angularVelocities")

def frozen_specs(attr):
    """stronger specs that have only a fixed value while a weaker spec has keyframes"""
    stack = attr.GetPropertyStack(Usd.TimeCode.EarliestTime())
    out = []
    for i, spec in enumerate(stack):
        if spec.layer.ListTimeSamplesForPath(spec.path): return out          # first keyed spec reached
        if spec.HasDefaultValue():
            if any(s.layer.ListTimeSamplesForPath(s.path) for s in stack[i + 1:]): out.append(spec)
    return out

report, fixes = [], []
for prim in stage.Traverse():
    names = []
    if prim.IsA(UsdGeom.PointInstancer): names = [a for a in ATTRS if prim.HasAttribute(a)]
    elif prim.IsA(UsdGeom.Xformable): names = [a.GetName() for a in prim.GetAttributes() if a.GetName().startswith("xformOp:")]
    for n in names:
        a = prim.GetAttribute(n)
        fr = frozen_specs(a)
        if fr: fixes += [(prim.GetPath(), n, s) for s in fr]
        if prim.IsA(UsdGeom.PointInstancer) and n == "positions":
            report.append((str(prim.GetPath()), a.GetNumTimeSamples(), len(fr)))

print("=== moving instancers (keyframes now playing / frozen by a stronger layer) ===")
for p, ns, nf in report:
    if ns > 1 or nf: print("  keys %4d  %s  %s" % (ns, "FROZEN" if nf else "ok    ", p))

backed = set()
for path, n, spec in fixes:
    lay = spec.layer
    if lay.identifier not in backed and lay.realPath:
        b = os.path.splitext(lay.realPath)[0] + "_backup.usda"
        if not os.path.exists(b): shutil.copyfile(lay.realPath, b)
        backed.add(lay.identifier)
    spec.ClearDefaultValue()
for lid in backed: Sdf.Layer.Find(lid).Save()
print("=== unfrozen %d values in: %s" % (len(fixes), ", ".join(os.path.basename(Sdf.Layer.Find(l).realPath) for l in backed) or "-"))
for path, n, spec in fixes[:30]: print("  ", path, n, "<-", os.path.basename(spec.layer.realPath or spec.layer.identifier))
if not fixes: print("Nothing frozen by a stronger layer. Send Claude the list above (keys = keyframes per instancer).")
else: print("Scrub the timeline now - cars should drive again. Backups: *_backup.usda next to the changed files.")
