#!/usr/bin/env python3
"""X11 helper for the hidden GNOME screen run.py starts (DISPLAY and XAUTHORITY come
from the environment).

  x.py tree            top-level windows bottom to top; for mutter frames, the client inside
  x.py wait TITLE [S]  waits for a mapped client whose title contains TITLE; prints its id
  x.py shot FILE       the screen as the windows stack: each top-level window's pixels pasted
                       bottom to top (there is no GNOME Shell here to take a screenshot)
  x.py win ID FILE     one window's pixels
  x.py mask TITLE      the mapped client titled exactly TITLE and the X events selected on it
                       by all clients: Wine selects KeyPress and ButtonPress on its windows
  x.py xtree           every X window under the root: id, map state, geometry, title
  x.py pixels          for each viewable X window of at least 600x400: its pixel at (w/2, 300)
                       read from the window itself (offscreen windows' own contents)
"""
import os, sys, time
from PIL import Image

from Xlib import X, display  # noqa: E402

d = display.Display()
root = d.screen().root
NET_NAME, UTF8 = d.intern_atom("_NET_WM_NAME"), d.intern_atom("UTF8_STRING")


def name(w):
    try:
        n = w.get_full_property(NET_NAME, UTF8)
        return n.value.decode(errors="replace") if n else (w.get_wm_name() or "")
    except Exception:
        return ""


def wmclass(w):
    try:
        c = w.get_wm_class()
        return c[1] if c else None
    except Exception:
        return None


def client_of(w):
    """The window itself if it has WM_CLASS, else a child that has (mutter's frames)."""
    if wmclass(w) and wmclass(w) != "mutter-x11-frames":
        return w
    try:
        for c in w.query_tree().children:
            if wmclass(c):
                return c
    except Exception:
        pass
    return None


def toplevels():
    out = []
    for w in root.query_tree().children:
        try:
            a, g = w.get_attributes(), w.get_geometry()
        except Exception:
            continue
        if a.map_state != X.IsViewable:
            continue
        out.append((w, a, g, client_of(w)))
    return out


def tree():
    for w, a, g, c in toplevels():
        cid = f" client 0x{c.id:08x}" if c is not None and c.id != w.id else ""
        print(f"0x{w.id:08x}{cid} OR={a.override_redirect} {g.width}x{g.height}+{g.x}+{g.y} "
              f"{wmclass(c) if c is not None else '-'} | {name(c) if c is not None else ''}")


def wait(title, secs=120):
    end = time.time() + secs
    while time.time() < end:
        for w, a, g, c in toplevels():
            if c is not None and title.lower() in name(c).lower():
                print(f"0x{c.id:08x}")
                return 0
        time.sleep(1)
    print("timeout", file=sys.stderr)
    return 1


def grab(w, g):
    raw = w.get_image(0, 0, g.width, g.height, X.ZPixmap, 0xFFFFFFFF)
    return Image.frombytes("RGBX", (g.width, g.height), raw.data, "raw", "BGRX").convert("RGB")


def shot(path):
    sw, sh = d.screen().width_in_pixels, d.screen().height_in_pixels
    canvas = Image.new("RGB", (sw, sh), (40, 40, 40))
    for w, a, g, c in toplevels():
        if g.width <= 1 or g.height <= 1:
            continue
        try:
            canvas.paste(grab(w, g), (g.x, g.y))
        except Exception as e:
            print(f"0x{w.id:08x}: {e}", file=sys.stderr)
    canvas.save(path)
    print(path)


def win(wid, path):
    w = d.create_resource_object("window", int(wid, 16))
    grab(w, w.get_geometry()).save(path)
    print(path)


def mask(title):
    for w, a, g, c in toplevels():
        if c is not None and name(c) == title:
            print(f"0x{c.id:08x} 0x{c.get_attributes().all_event_masks:x}")
            return 0
    return 1


def xtree(w=None, depth=0):
    w = w or root
    try:
        g, a = w.get_geometry(), w.get_attributes()
        state = {0: "unmapped", 1: "unviewable", 2: "viewable"}.get(a.map_state, a.map_state)
        print("%s0x%x %s %dx%d+%d+%d %r" % ("  " * depth, w.id, state, g.width, g.height, g.x, g.y, name(w)))
        for c in w.query_tree().children:
            xtree(c, depth + 1)
    except Exception as e:  # a window that went meanwhile
        print("%s0x%x gone (%s)" % ("  " * depth, w.id, type(e).__name__))


def pixels(w=None, depth=0):
    w = w or root
    try:
        g, a = w.get_geometry(), w.get_attributes()
        if a.map_state == 2 and g.width >= 600 and g.height >= 400 and w != root:
            try:
                raw = w.get_image(g.width // 2, min(300, g.height // 2), 1, 1, X.ZPixmap, 0xFFFFFFFF).data
                px = tuple(raw[2::-1]) if len(raw) >= 3 else None  # BGRX
            except Exception as e:
                px = type(e).__name__
            print("%s0x%x %dx%d+%d+%d pixel %s" % ("  " * depth, w.id, g.width, g.height, g.x, g.y, px))
        for c in w.query_tree().children:
            pixels(c, depth + 1)
    except Exception:
        pass


cmd = sys.argv[1]
if cmd == "tree":
    tree()
elif cmd == "wait":
    sys.exit(wait(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 120))
elif cmd == "shot":
    shot(sys.argv[2])
elif cmd == "win":
    win(sys.argv[2], sys.argv[3])
elif cmd == "xtree":
    xtree()
elif cmd == "pixels":
    pixels()
elif cmd == "mask":
    sys.exit(mask(sys.argv[2]))
