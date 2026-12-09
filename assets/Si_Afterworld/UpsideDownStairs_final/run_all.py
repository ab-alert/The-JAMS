# THE ESCAPE - build the whole Upside Down look in one go (school PC / any PC).
# Put this folder's files next to UpsideDownStairs_v3.usda (merge the textures folder), open the scene in USD Composer,
# then in Window > Script Editor run:
#   exec(open(r"<scene folder>/run_all.py").read())
# Takes a few minutes (the UI freezes while it builds). Afterwards press Ctrl+S to keep it.
import os, time, omni.usd
F = os.path.dirname(omni.usd.get_context().get_stage().GetRootLayer().realPath).replace("\\", "/") + "/"
STEPS = ["upside_atmosphere.py",   # look, fog, grade, realistic towers, megastructures, mountains, bridge, dam, traffic
         "upside_street.py",       # traffic lights, cars that stop, pedestrians on the avenue
         "upside_lights.py",       # glass skyscrapers, lit windows
         "upside_citytraffic.py",  # cars + people on all streets
         "upside_ground.py",       # real roads, sidewalks, lamps, puddles
         "upside_terrain.py",      # mountains around the city
         "upside_stairfix.py",     # no ice on the last steps
         "upside_show.py",         # show cameras, brighter vehicle lights
         "upside_mothership.py"]   # mothership, cables, fighters, missiles, cloud decks, dark grade (reference film 2)
for s_ in STEPS:
    t0 = time.time()
    try:
        exec(open(F + s_).read(), globals())
        print("[run_all] %-24s ok  (%.0f s)" % (s_, time.time() - t0))
    except Exception as e:
        import traceback; traceback.print_exc(); print("[run_all] %-24s FAILED: %s" % (s_, e))
print("[run_all] done - press Ctrl+S to save")
