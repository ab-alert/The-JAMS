# Remove leftovers from the video / test runs so the Stage only shows the scene. Undo with Ctrl+Z.
#   exec(open("D:/DSC553/UpsideDownStairs_final/cleanup_stage.py").read())
import omni.usd, omni.kit.commands
stage = omni.usd.get_context().get_stage()
JUNK = [
    "/World/TourCam",                                   # camera used only for the video recordings
    "/World/Worlds/Aquarium", "/World/Portals/To_Aquarium", "/World/Portals/Back_from_Aquarium",   # removed world
    "/World/OtherWorld", "/World/TDScreenExit",         # old single-portal test
]
# optional - set to True to also remove these (they belong to the original scene / the Cesium plug-in)
ALSO_CAMERAS = False     # /World/UpsideCam, /World/WalkCam
ALSO_CESIUM = False      # /Cesium, /CesiumGeoreference, /CesiumServers
if ALSO_CAMERAS: JUNK += ["/World/UpsideCam", "/World/WalkCam"]
if ALSO_CESIUM: JUNK += ["/Cesium", "/CesiumGeoreference", "/CesiumServers"]
for p in stage.GetPrimAtPath("/World/Looks").GetChildren() if stage.GetPrimAtPath("/World/Looks") else []:
    if p.GetName().startswith("DoorMat_"): JUNK.append(str(p.GetPath()))
found = [p for p in JUNK if stage.GetPrimAtPath(p)]
if found:
    omni.kit.commands.execute("DeletePrims", paths=found)
for p in found: print("Cleanup: removed", p)
print("Cleanup: done (%d removed). Ctrl+Z brings them back. Save with Ctrl+S to keep it." % len(found))
