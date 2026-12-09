# THE ESCAPE - the portal's own behaviour (Omniverse Python Scripting component).
# Attached to each portal prim in the USD file; runs by itself when you press Play in USD Composer.
# What a portal does is stored on the portal prim (Property panel, "portal:" attributes):
#   portal:destWorld     world shown after going through ("" = Upside Down)
#   portal:arriveFrame   where you step out (matrix), or
#   portal:arrivePortal  step out of another portal (path)
#   portal:circle        size of the round opening inside the 16:9 picture (1 = top to bottom)
#   portal:isStart       the first portal: Play starts the TD link and puts everything back at the start
import builtins
import omni.usd
from omni.kit.scripting import BehaviorScript
from pxr import Usd, UsdGeom, Gf, Sdf
try:
    from omni.kit.viewport.utility import get_active_viewport
except Exception:
    get_active_viewport = None

import os as _os
def _folder():
    return _os.path.dirname(omni.usd.get_context().get_stage().GetRootLayer().realPath).replace("\\", "/") + "/"
T = Usd.TimeCode.Default()


def _wx(prim):
    return UsdGeom.Xformable(prim).ComputeLocalToWorldTransform(T)


def _ortho(M):
    z = Gf.Vec3d(M[2][0], M[2][1], M[2][2]).GetNormalized()
    x = Gf.Vec3d(M[0][0], M[0][1], M[0][2]).GetNormalized()
    y = Gf.Cross(z, x).GetNormalized(); x = Gf.Cross(y, z).GetNormalized()
    t = M.ExtractTranslation()
    return Gf.Matrix4d(x[0], x[1], x[2], 0, y[0], y[1], y[2], 0, z[0], z[1], z[2], 0, t[0], t[1], t[2], 1)


def _get(prim, name, default=None):
    a = prim.GetAttribute(name)
    v = a.Get() if a else None
    return default if v is None else v


class PortalBehavior(BehaviorScript):
    def on_init(self):
        self._prev = None
        self._half_h = None

    # ---- helpers ----
    def _stage(self):
        return omni.usd.get_context().get_stage()

    def _me(self):
        return self._stage().GetPrimAtPath(self.prim_path)

    def _cam(self):
        path = "/OmniverseKit_Persp"
        try:
            if get_active_viewport: path = str(get_active_viewport().camera_path)
        except Exception:
            pass
        return self._stage().GetPrimAtPath(path)

    def _offset(self):
        world = self._stage().GetPrimAtPath("/World")
        return UsdGeom.Xformable(world).GetLocalTransformation()

    def _set_offset(self, m):
        stage = self._stage()
        with Usd.EditContext(stage, stage.GetSessionLayer()):
            UsdGeom.Xformable(stage.GetPrimAtPath("/World")).MakeMatrixXform().Set(Gf.Matrix4d(m))

    def _show_only(self, name):
        stage = self._stage()
        ws = stage.GetPrimAtPath("/World/Worlds")
        if not ws: return
        with Usd.EditContext(stage, stage.GetSessionLayer()):
            for c in ws.GetChildren():
                img = UsdGeom.Imageable(c)
                img.MakeVisible() if c.GetName() == name else img.MakeInvisible()

    def _reset(self):
        self._set_offset(Gf.Matrix4d(1))
        self._show_only(None)

    # ---- timeline ----
    def on_play(self):
        self._prev = None
        me = self._me()
        if me and _get(me, "portal:isStart", False):
            self._reset()
            ns = builtins.__dict__.setdefault("_ESCAPE_TD_NS", {})
            if not ns.get("started"):                       # live TouchDesigner picture, once per Composer session
                try:
                    exec(open(_folder() + "composer_frame_receiver.py").read(), ns)
                    ns["started"] = True
                except Exception as e:
                    print("Portal: TD link not started ->", e)
            print("Portal: Play - start in the Upside Down, fly through", me.GetName())

    def on_stop(self):
        self._prev = None
        me = self._me()
        if me and _get(me, "portal:isStart", False):
            self._reset()

    def on_update(self, current_time, delta_time):
        me, cam = self._me(), self._cam()
        if not me or not cam: return
        if self._half_h is None:
            pts = UsdGeom.Mesh(me).GetPointsAttr().Get() or [Gf.Vec3f(0, 1, 0)]
            self._half_h = max(abs(p[1]) for p in pts)
        M = _wx(me)
        loc = M.GetInverse().Transform(_wx(cam).ExtractTranslation())
        prev, self._prev = self._prev, loc
        if prev is None: return
        if (loc - prev).GetLength() > 20 * self._half_h: return          # the world just moved (another portal) - ignore
        if not (prev[2] > 0 and loc[2] <= 0): return                     # only front -> back
        t = prev[2] / (prev[2] - loc[2]); hit = prev + (loc - prev) * t
        if (hit[0] ** 2 + hit[1] ** 2) ** 0.5 > self._half_h * _get(me, "portal:circle", 0.85): return
        self._go_through(me, M)

    def _go_through(self, me, M):
        stage = self._stage()
        O = self._offset()
        Fp = _ortho(M * O.GetInverse())
        target = _get(me, "portal:arrivePortal", "")
        if target and stage.GetPrimAtPath(target):
            Fd = _ortho(_wx(stage.GetPrimAtPath(target)) * O.GetInverse())
        else:
            Fd = Gf.Matrix4d(_get(me, "portal:arriveFrame", Gf.Matrix4d(1)))
        self._set_offset(Fd.GetInverse() * Fp * O)
        dest = _get(me, "portal:destWorld", "") or None
        self._show_only(dest)
        self._prev = None
        print("Portal:", me.GetName(), "->", dest or "Upside Down")
