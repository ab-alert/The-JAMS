# THE ESCAPE - UpsideCam speed ramp. Frame numbers below are the timeline BEFORE any ramp
# (the 2x / first-100-frames speed-ups stay). Always re-computed from the untouched copy (*_camBackup3.usda),
# so you can change the numbers and run it again as often as you like - it never stacks.
#   0-A unchanged | A-B slowed to SLOW1 with a HOLD-frame freeze at HOLD_AT | B-C unchanged | after C slowed to SLOW2
#   exec(open(r"<scene folder>/retime_cam.py").read())
import os, shutil, math, bisect
import omni.usd
from pxr import Usd, Sdf, Gf

SLOW1, A, B = 0.55, 164.0, 194.0     # 164-194 at 0.55x speed   (was 0.8)
HOLD_AT, HOLD = 179.0, 8.0           # freeze 8 frames (1/3 s) at frame 179   (was 1)
SLOW2, C = 0.5, 216.0                # after 216 at 0.5x speed   (was 0.7)

s = omni.usd.get_context().get_stage()
cam = s.GetPrimAtPath("/World/UpsideCam")


def fwd(t):
    """original frame -> new frame"""
    if t <= A:
        return t
    if t <= HOLD_AT:
        return A + (t - A) / SLOW1
    if t <= B:
        return A + (t - A) / SLOW1 + HOLD
    if t <= C:
        return fwd(B) + (t - B)
    return fwd(C) + (t - C) / SLOW2


def inv(n):
    """new frame -> original frame"""
    h0 = fwd(HOLD_AT)
    if n <= A:
        return n
    if n <= h0:
        return A + (n - A) * SLOW1
    if n <= h0 + HOLD:
        return HOLD_AT
    if n <= fwd(B):
        return HOLD_AT + (n - h0 - HOLD) * SLOW1
    if n <= fwd(C):
        return B + (n - fwd(B))
    return C + (n - fwd(C)) * SLOW2


def lerp(a, b, w):
    try:
        if isinstance(a, Gf.Matrix4d):
            return a * (1.0 - w) + b * w
        return a + (b - a) * w
    except Exception:
        return a                                   # tokens / bools: hold


def sample(src, path, keys, t):
    t = min(max(t, keys[0]), keys[-1])
    i = bisect.bisect_right(keys, t) - 1
    k0 = keys[i]
    v0 = src.QueryTimeSample(path, k0)
    if i + 1 >= len(keys) or t == k0:
        return v0
    k1 = keys[i + 1]
    return lerp(v0, src.QueryTimeSample(path, k1), (t - k0) / (k1 - k0))


jobs = []
for a in cam.GetAttributes():
    for spec in a.GetPropertyStack():
        if spec.layer.ListTimeSamplesForPath(spec.path):
            jobs.append((a, spec))
            break

saved = set()
for a, spec in jobs:
    lay = spec.layer
    b = os.path.splitext(lay.realPath)[0] + "_camBackup3.usda"
    if not os.path.exists(b):
        shutil.copyfile(lay.realPath, b)            # first run: keep the un-ramped camera
    src = Sdf.Layer.FindOrOpen(b)
    src.Reload()
    keys = sorted(src.ListTimeSamplesForPath(spec.path))
    if not keys:
        print("no keys in backup for", a.GetName()); continue
    end_new = fwd(keys[-1])
    vals = [(n, sample(src, spec.path, keys, inv(n))) for n in range(0, int(math.ceil(end_new)) + 1)]
    for t in lay.ListTimeSamplesForPath(spec.path):
        lay.EraseTimeSample(spec.path, t)
    for n, v in vals:
        if v is not None:
            lay.SetTimeSample(spec.path, n, v)
    saved.add(lay.identifier)
    print("retimed %-28s ends at frame %.0f = %.2f s (un-ramped end %.0f)" % (a.GetName(), end_new, end_new / 24.0, keys[-1]))
for lid in saved:
    Sdf.Layer.Find(lid).Save()
print("Change SLOW1 / HOLD / SLOW2 at the top and run again to re-tune (always from the un-ramped camera).")
