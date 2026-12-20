#! python 3
# Rhino on Linux shader warm-up: run inside Rhino 7, 8 or 9 by rhino-prepare. Draws a few
# kinds of objects in every display mode in each viewport once, so the graphics driver
# compiles and caches its shaders now instead of when the user first works, then closes
# Rhino without saving. Python 2 (Rhino 7) and 3 (Rhino 8 and 9).
import os
import time
import Rhino
import scriptcontext as sc

DONE = r"C:\users\Public\rhino-linux-warmup.done"
doc = sc.doc
log = []


def run(macro):
    Rhino.RhinoApp.RunScript(macro, False)


for macro in ["_-Box 0,0,0 10,10,0 10", "_-Sphere 30,0,5 5", "_-Cylinder 0,30,0 5 10",
              "_-Torus 30,30,5 8 2", "_-Line 0,-20,0 40,-20,0", "_-Circle 20,-30,0 5",
              "_-Plane 50,0,0 60,10,0", "_-Text 0,50,0 Rhino _Enter"]:
    run(macro)
try:
    run("_-SubDBox 50,30,0 60,40,0 10 _Enter")
except Exception:
    pass
run("_SelNone")
run("_ZoomExtents _All")

modes = [m for m in Rhino.Display.DisplayModeDescription.GetDisplayModes()
         if "Raytraced" not in m.EnglishName]  # Cycles renders on and on; not a shader cache
views = list(doc.Views)
def settle(seconds):
    # Redraw only asks for a draw; Rhino draws while it handles its messages
    end = time.time() + seconds
    while time.time() < end:
        Rhino.RhinoApp.Wait()
        time.sleep(0.02)


for mode in modes:
    t = time.time()
    for view in views:
        view.ActiveViewport.DisplayMode = mode
        view.Redraw()
    settle(0.5)
    log.append("%s %.0f ms" % (mode.EnglishName, (time.time() - t) * 1000))
for view in views:  # back to what a new model starts with
    view.ActiveViewport.DisplayMode = Rhino.Display.DisplayModeDescription.FindByName(
        "Shaded" if view.ActiveViewport.IsPerspectiveProjection else "Wireframe") or view.ActiveViewport.DisplayMode
    view.Redraw()

doc.Modified = False
with open(DONE, "w") as f:
    f.write("\n".join(log) + "\n")


def exit_when_idle(sender, e):
    Rhino.RhinoApp.Idle -= exit_when_idle
    doc.Modified = False
    Rhino.RhinoApp.RunScript("_Exit", False)


Rhino.RhinoApp.Idle += exit_when_idle
