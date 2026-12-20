#! python 3
"""Runs inside Rhino 8 or 9 (startup command, see run_perf.py): times Rhino's start,
the first and second use of some commands (.NET compiles a method the first time it
runs) and the first and second drawing of each display mode (shaders compile the
first time), writes perf.json, then closes Rhino."""
import json, os, time
import System
import Rhino
import scriptcontext as sc

OUT = r"C:\users\Public\perftest"
started = System.Diagnostics.Process.GetCurrentProcess().StartTime
res = {"rhino": str(Rhino.RhinoApp.Version), "start_s": (System.DateTime.Now - started).TotalSeconds,
       "commands": [], "modes": []}


def ms(f):
    t = time.perf_counter()
    f()
    return round((time.perf_counter() - t) * 1000)


doc = sc.doc
COMMANDS = ["_-Box 0,0,0 10,10,0 10", "_-Sphere 30,0,5 5", "_-Cylinder 0,30,0 5 10",
            "_-Torus 30,30,5 8 2", "_SelAll", "_-Array 2 1 1 0 0 0 40,0,0 _Enter", "_SelNone",
            "_ZoomExtents"]
for c in COMMANDS:
    first = ms(lambda: Rhino.RhinoApp.RunScript(c, False))
    res["commands"].append({"command": c, "first_ms": first})
for c in ["_-Box 0,0,40 5,5,40 5", "_-Sphere 0,0,60 3"]:
    res["commands"].append({"command": c + " (again)", "first_ms": ms(lambda: Rhino.RhinoApp.RunScript(c, False))})

view = doc.Views.Find("Perspective", False) or doc.Views.ActiveView
doc.Views.ActiveView = view
size = System.Drawing.Size(1280, 800)
for mode in Rhino.Display.DisplayModeDescription.GetDisplayModes():
    name = mode.EnglishName
    if "Raytraced" in name:
        continue  # Cycles keeps rendering; not a shader compile
    view.ActiveViewport.DisplayMode = mode
    first = ms(lambda: view.CaptureToBitmap(size))
    second = ms(lambda: view.CaptureToBitmap(size))
    res["modes"].append({"mode": name, "first_ms": first, "second_ms": second})

doc.Modified = False
res["exit_at"] = time.time()  # Unix time, for the close measurement in run_perf.py (Exit follows at once)
with open(os.path.join(OUT, "perf.json.tmp"), "w") as f:
    json.dump(res, f, indent=1)
os.replace(os.path.join(OUT, "perf.json.tmp"), os.path.join(OUT, "perf.json"))


def exit_when_idle(sender, e):
    # the Exit command as a user types it, once this script has returned
    Rhino.RhinoApp.Idle -= exit_when_idle
    Rhino.RhinoApp.RunScript("_Exit", False)


Rhino.RhinoApp.Idle += exit_when_idle
