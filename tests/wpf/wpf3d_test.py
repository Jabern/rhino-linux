#! python2
# Runs inside Rhino 8 or 9 (IronPython 2.7): opens a WPF window with a Viewport3D
# (a red box, lit, on a gray background), as Octopus and other plug-ins with WPF 3D
# do (issue #16), then maximizes, restores, minimizes and resizes it. Before each
# step's screenshot it writes step-<name>.ready and waits for run_wpf3d.py's
# step-<name>.done. Writes result.json at the end.
import json, os, time, traceback
DIR = r"C:\users\Public\wpf3dtest"
log = {"steps": [], "tier": None}


def finish():
    with open(os.path.join(DIR, "result.json"), "w") as f:
        json.dump(log, f)
    open(os.path.join(DIR, "all.done"), "w").close()


try:
    import clr
    clr.AddReference("PresentationFramework")
    clr.AddReference("PresentationCore")
    clr.AddReference("WindowsBase")
    import System
    import Rhino
    from System.Windows import Window, WindowState
    from System.Windows.Controls import Viewport3D
    from System.Windows.Media import Colors, SolidColorBrush, Color
    from System.Windows.Media.Media3D import (Model3DGroup, GeometryModel3D, MeshGeometry3D, DiffuseMaterial,
                                              PerspectiveCamera, DirectionalLight, AmbientLight, ModelVisual3D,
                                              Point3D, Vector3D, Point3DCollection)
    from System.Windows.Media import Int32Collection
except Exception:
    log["error"] = traceback.format_exc()
    finish()
    raise

TITLE = "WPF3D test window"


def pump(seconds):
    end = time.time() + seconds
    while time.time() < end:
        Rhino.RhinoApp.Wait()
        time.sleep(0.02)


def step(name, timeout=60):
    pump(4)
    open(os.path.join(DIR, "step-%s.ready" % name), "w").close()
    done = os.path.join(DIR, "step-%s.done" % name)
    end = time.time() + timeout
    while not os.path.exists(done) and time.time() < end:
        pump(0.1)
    log["steps"].append(name)


def box():
    m = MeshGeometry3D()
    pts = Point3DCollection()
    for x, y, z in [(-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),(-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1)]:
        pts.Add(Point3D(x, y, z))
    m.Positions = pts
    idx = Int32Collection()
    for i in [0,2,1,0,3,2, 4,5,6,4,6,7, 0,1,5,0,5,4, 2,3,7,2,7,6, 1,2,6,1,6,5, 3,0,4,3,4,7]:
        idx.Add(i)
    m.TriangleIndices = idx
    return m


try:
    log["tier"] = System.Windows.Media.RenderCapability.Tier >> 16
    w = Window()
    w.Title = TITLE
    w.Width, w.Height = 640, 480
    w.Background = SolidColorBrush(Color.FromRgb(64, 64, 64))
    vp = Viewport3D()
    cam = PerspectiveCamera(Point3D(4, 3, 5), Vector3D(-4, -3, -5), Vector3D(0, 1, 0), 45)
    vp.Camera = cam
    grp = Model3DGroup()
    grp.Children.Add(AmbientLight(Color.FromRgb(80, 80, 80)))
    grp.Children.Add(DirectionalLight(Colors.White, Vector3D(-1, -2, -3)))
    grp.Children.Add(GeometryModel3D(box(), DiffuseMaterial(SolidColorBrush(Color.FromRgb(220, 30, 30)))))
    mv = ModelVisual3D()
    mv.Content = grp
    vp.Children.Add(mv)
    if os.path.exists(os.path.join(DIR, "content-2d")):
        # 2D only: a red rectangle, no Viewport3D
        from System.Windows.Shapes import Rectangle
        r = Rectangle()
        r.Width, r.Height = 300, 200
        r.Fill = SolidColorBrush(Color.FromRgb(220, 30, 30))
        w.Content = r
    else:
        w.Content = vp
    w.Show()
    step("open")
    w.WindowState = WindowState.Maximized
    step("maximized")
    w.WindowState = WindowState.Normal
    step("restored")
    w.WindowState = WindowState.Minimized
    pump(2)
    w.WindowState = WindowState.Normal
    w.Activate()
    step("unminimized")
    w.Width, w.Height = 900, 650
    step("resized")
    w.Close()
    log["ok"] = True
except Exception:
    log["error"] = traceback.format_exc()
finish()
