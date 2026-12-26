#! python2
# Runs inside Rhino 8 or 9 (IronPython 2.7, so no f-strings): tests WebView2 through
# Eto's WebView, the control Rhino's own panels use, and through its CoreWebView2.
# Started by run.py with  /runscript="_-RunPythonScript C:\users\Public\wv2test\rhino_wv2_tests.py"
# Writes C:\users\Public\wv2test\results.json, then the UI steps: for each it writes
# step-<name>.ready and waits for run.py's step-<name>.done (after its screenshot).
import clr, json, os, time, traceback
clr.AddReference("Eto")
clr.AddReference("Microsoft.Web.WebView2.Core")
import System
import Eto.Forms as ef
import Eto.Drawing as ed
import Rhino
from Microsoft.Web.WebView2.Core import CoreWebView2WebResourceContext

DIR = r"C:\users\Public\wv2test"
RESULTS = os.path.join(DIR, "results.json")
results = []


def pump_until(cond, timeout):
    end = time.time() + timeout
    while time.time() < end:
        Rhino.RhinoApp.Wait()
        if cond():
            return True
        time.sleep(0.02)
    return cond()


def save(done=False):
    with open(RESULTS + ".tmp", "w") as f:
        json.dump({"rhino": str(Rhino.RhinoApp.Version), "done": done, "results": results}, f, indent=1)
    if os.path.exists(RESULTS):
        os.remove(RESULTS)
    os.rename(RESULTS + ".tmp", RESULTS)


def test(name):
    def wrap(fn):
        t0 = time.time()
        try:
            detail = fn()
            ok = True
        except Exception as e:
            ok, detail = False, "%s: %s" % (type(e).__name__, e)
            if not isinstance(e, AssertionError):
                detail += "\n" + traceback.format_exc()[-800:]
        results.append({"name": name, "ok": ok, "ms": int((time.time() - t0) * 1000), "detail": detail})
        print("WV2TEST %s %s %s" % ("PASS" if ok else "FAIL", name, detail))
        save()
        return fn
    return wrap


class Browser(object):
    """An Eto form with a WebView, as Rhino's panels and dialogs host theirs."""
    def __init__(self, title):
        self.loaded, self.loading, self.cancel = [], [], []
        self.wv = ef.WebView()
        self.wv.DocumentLoaded += lambda s, e: self.loaded.append(str(e.Uri))
        self.wv.DocumentLoading += self._loading
        self.form = ef.Form(Title=title, ClientSize=ed.Size(900, 650), Content=self.wv)
        self.form.Show()

    def _loading(self, s, e):
        self.loading.append(str(e.Uri))
        if any(c in str(e.Uri) for c in self.cancel):
            e.Cancel = True

    def load_html(self, html, timeout=30):
        n = len(self.loaded)
        self.wv.LoadHtml(html)
        assert pump_until(lambda: len(self.loaded) > n, timeout), "DocumentLoaded never came"

    def go(self, url, timeout=30):
        n = len(self.loaded)
        self.wv.Url = System.Uri(url)
        assert pump_until(lambda: len(self.loaded) > n, timeout), "DocumentLoaded never came for " + url
        return self.loaded[-1]

    def js(self, script):
        return self.wv.ExecuteScript(script)

    @property
    def core(self):
        ctl = self.wv.ControlObject
        assert pump_until(lambda: ctl.CoreWebView2 is not None, 20), "CoreWebView2 never initialised"
        return ctl.CoreWebView2

    def close(self):
        self.form.Close()


if not os.path.isdir(DIR):
    os.makedirs(DIR)
with open(os.path.join(DIR, "page.html"), "w") as f:
    f.write("<!doctype html><title>local page</title><body><h1 id=h>Local file</h1></body>")

b = [None]


@test("open: a WebView loads an HTML string")
def _():
    t0 = time.time()
    b[0] = Browser("WV2 test")
    b[0].load_html("<!doctype html><title>t1</title><body style='background:#2a6'><h1>WebView2 test</h1></body>", 60)
    title = b[0].wv.DocumentTitle
    assert title == "t1", "title is %r" % title
    return "first load %.1f s" % (time.time() - t0)


@test("script: ExecuteScript returns the page's values")
def _():
    r = [b[0].js("return 1+2;"), b[0].js("return 123;"), b[0].js("return 'a\"b';"),
         b[0].js("return JSON.stringify({x: [1, 2.5, null]});")]
    assert r[0] == "3", "1+2 gave %r" % r[0]
    assert r[1] == "123", "123 gave %r" % r[1]
    # Eto (WPF) strips the quotes of the JSON string Microsoft's WebView2 returns but
    # leaves its escapes: Edge gives a\\"b here, so Rhino's code expects that
    assert r[2] == 'a\\"b', "string gave %r" % r[2]
    assert r[3] == '{\\"x\\":[1,2.5,null]}', "JSON gave %r" % r[3]
    return repr(r)


@test("local file: file:///C:/ page loads and reports a C: address")
def _():
    b[0].go("file:///C:/users/Public/wv2test/page.html")
    href = b[0].js("return location.href;")
    h1 = b[0].js("return document.getElementById('h').textContent;")
    assert href.lower().startswith("file:///c:/"), "location.href is %r" % href
    assert h1 == "Local file", "h1 is %r" % h1
    return href


@test("network: https://www.rhino3d.com/ loads")
def _():
    t0 = time.time()
    b[0].go("https://www.rhino3d.com/", 60)
    title = b[0].wv.DocumentTitle
    assert title, "empty title"
    return "%r in %.1f s" % (title, time.time() - t0)


@test("cancel: a navigation cancelled in DocumentLoading does not hang")
def _():
    b[0].cancel.append("cancel-me")
    n = len(b[0].loading)
    b[0].wv.Url = System.Uri("https://www.rhino3d.com/?cancel-me")
    pump_until(lambda: len(b[0].loading) > n, 15)
    assert len(b[0].loading) > n, "DocumentLoading never came"
    pump_until(lambda: False, 2)
    cancelled_loaded = any("cancel-me" in u for u in b[0].loaded)
    b[0].wv.LoadHtml("<title>after cancel</title>after")
    assert pump_until(lambda: b[0].wv.DocumentTitle == "after cancel", 30), \
        "next page never loaded, title %r" % b[0].wv.DocumentTitle
    return "DocumentLoaded for the cancelled navigation: %s" % cancelled_loaded


@test("core: CoreWebView2 version and settings")
def _():
    core = b[0].core
    s = core.Settings
    return "browser %s, script %s, web messages %s, dev tools %s" % (
        core.Environment.BrowserVersionString, s.IsScriptEnabled, s.IsWebMessageEnabled, s.AreDevToolsEnabled)


@test("web message: page postMessage reaches .NET as JSON")
def _():
    core, got = b[0].core, []
    def on_msg(s, e):
        got.append(e.WebMessageAsJson)
    core.WebMessageReceived += on_msg
    try:
        b[0].js("window.chrome.webview.postMessage({n: 5, s: 'x'}); return 0;")
        assert pump_until(lambda: got, 10), "no WebMessageReceived"
    finally:
        core.WebMessageReceived -= on_msg
    assert json.loads(got[0]) == {"n": 5, "s": "x"}, "got %r" % got[0]
    return got[0]


@test("resource filter: WebResourceRequested serves a page")
def _():
    core = b[0].core
    def on_req(s, e):
        html = System.Text.Encoding.UTF8.GetBytes("<title>served</title><body>served by .NET</body>")
        e.Response = core.Environment.CreateWebResourceResponse(
            System.IO.MemoryStream(html), 200, "OK", "Content-Type: text/html")
    core.AddWebResourceRequestedFilter("https://wv2test.example/*", CoreWebView2WebResourceContext.Document)
    core.WebResourceRequested += on_req
    try:
        b[0].go("https://wv2test.example/page", 20)
        title = b[0].wv.DocumentTitle
    finally:
        core.WebResourceRequested -= on_req
        core.RemoveWebResourceRequestedFilter("https://wv2test.example/*", CoreWebView2WebResourceContext.Document)
    assert title == "served", "title %r" % title
    return "ok"


class LocalServer(object):
    """A tiny HTTP server on 127.0.0.1 for the filter tests, polled from the UI thread:
    it records each request's arrival time, path and headers, so a test can check what
    really reached the network. Browsers may open idle connections, so it reads only
    what has arrived and never blocks."""
    PAGE = "<title>Rhino local test</title><body>local</body>"

    def __init__(self):
        import System.Net, System.Net.Sockets
        self.listener = System.Net.Sockets.TcpListener(System.Net.IPAddress.Loopback, 0)
        self.listener.Start()
        self.port = self.listener.LocalEndpoint.Port
        self.conns, self.requests = [], []  # requests: (time, path, {lower-case header: value})

    def poll(self):
        while self.listener.Pending():
            self.conns.append([self.listener.AcceptTcpClient(), ""])
        for c in list(self.conns):
            client, text = c
            try:
                n = client.Available
                if n:
                    buf = System.Array.CreateInstance(System.Byte, n)
                    got = client.GetStream().Read(buf, 0, n)
                    c[1] = text = text + System.Text.Encoding.ASCII.GetString(buf, 0, got)
                if "\r\n\r\n" not in text:
                    continue
                lines = text.split("\r\n\r\n")[0].split("\r\n")
                headers = dict((k.strip().lower(), v.strip()) for k, _, v in
                               (l.partition(":") for l in lines[1:]))
                path = lines[0].split(" ")[1] if len(lines[0].split(" ")) > 1 else ""
                self.requests.append((time.time(), path, headers))
                body = self.PAGE if path.startswith("/?") else ""
                status = "200 OK" if body else "404 Not Found"
                data = System.Text.Encoding.UTF8.GetBytes(
                    "HTTP/1.1 %s\r\nContent-Type: text/html\r\nContent-Length: %d\r\nConnection: close\r\n\r\n%s"
                    % (status, len(body), body))
                client.GetStream().Write(data, 0, data.Length)
            except Exception:
                pass  # a connection the browser dropped
            client.Close()
            self.conns.remove(c)

    def stop(self):
        for client, _ in self.conns:
            client.Close()
        self.listener.Stop()


def load_through_filter(url, handler, tick=None, title_word="Rhino"):
    """Navigates to url with a WebResourceRequested filter for http*://* on every
    resource type, as Revit's Account Details dialog adds, and the given handler on it.
    tick() is called while waiting (to complete deferrals, serve local requests)."""
    from Microsoft.Web.WebView2.Core import CoreWebView2WebResourceContext as Ctx
    core, seen, done, errors = b[0].core, [], [], []
    def on_req(s, e):
        try:
            seen.append(str(e.Request.Uri))
            handler(e)
        except Exception as x:
            errors.append(str(x))
    def on_done(s, e):
        done.append((e.IsSuccess, str(e.WebErrorStatus)))
    def wait():
        if tick:
            tick()
        return bool(done)
    core.AddWebResourceRequestedFilter("http*://*", Ctx.All)
    try:
        core.WebResourceRequested += on_req
        try:
            core.NavigationCompleted += on_done
            try:
                core.Navigate(url)
                pump_until(wait, 60)
                # let a failed navigation's retry end here, not in the next test
                pump_until(lambda: tick() if tick else False, 1 if done and done[0][0] else 4)
            finally:
                core.NavigationCompleted -= on_done
        finally:
            core.WebResourceRequested -= on_req
    finally:
        core.RemoveWebResourceRequestedFilter("http*://*", Ctx.All)
    title = b[0].wv.DocumentTitle
    detail = "NavigationCompleted %r, title %r, %d requests through the handler (first %s)" % (
        done[0] if done else None, title, len(seen), seen[0][:60] if seen else None)
    assert not errors, "handler raised: %s; %s" % (errors[0], detail)
    assert any(u.startswith(url) for u in seen), "the page's request never reached the handler; " + detail
    assert done, "no NavigationCompleted; " + detail
    assert done[0][0], "navigation failed; " + detail
    assert title and title_word in title, "not the page's title; " + detail
    return detail


def nonce():
    return "%d" % (time.time() * 1000)


def rhino3d(tag):
    return "https://www.rhino3d.com/?wv2filter=%s-%s" % (tag, nonce())


@test("filter http*://*, handler does nothing: https page loads")
def _():
    return load_through_filter(rhino3d("none"), lambda e: None)


@test("filter http*://*, handler takes a deferral, completes it later: page loads, request waits")
def _():
    pending, completed = [], []  # completed: (time, uri)
    def handler(e):
        pending.append((time.time(), str(e.Request.Uri), e.GetDeferral()))
    def complete_due(delay):
        while pending and time.time() - pending[0][0] >= delay:
            t, uri, d = pending.pop(0)
            completed.append((time.time(), uri))
            d.Complete()
    try:
        detail = load_through_filter(rhino3d("deferral"), handler, lambda: complete_due(0.2))
        # the request must reach the network only after Complete(): hold a local page's
        # request 1 s and see when the server gets it
        srv = LocalServer()
        try:
            url = "http://127.0.0.1:%d/?wv2filter=deferral-%s" % (srv.port, nonce())
            def tick():
                srv.poll()
                complete_due(1.0)
            load_through_filter(url, handler, tick)
        finally:
            srv.stop()
    finally:
        while pending:  # never leave a request held
            pending.pop(0)[2].Complete()
    done_at = [t for t, uri in completed if uri.startswith(url)]
    got_at = [t for t, path, h in srv.requests if path.startswith("/?wv2filter=deferral")]
    assert done_at, "the local page's deferral was never completed"
    assert got_at, "the local server never got the page's request"
    assert got_at[0] >= done_at[0], "the request reached the server %.2f s before Complete()" % (done_at[0] - got_at[0])
    return "%s; the local page's request reached the server %.2f s after Complete()" % (
        detail, got_at[0] - done_at[0])


@test("filter http*://*, handler adds a request header: page loads, header is sent")
def _():
    def handler(e):
        e.Request.Headers.SetHeader("X-WV2-Test", "1")
    detail = load_through_filter(rhino3d("header"), handler)
    srv = LocalServer()
    try:
        url = "http://127.0.0.1:%d/?wv2filter=header-%s" % (srv.port, nonce())
        load_through_filter(url, handler, srv.poll)
    finally:
        srv.stop()
    page = [h for t, path, h in srv.requests if path.startswith("/?wv2filter=header")]
    assert page, "the local server never got the page's request"
    assert page[0].get("x-wv2-test") == "1", "header not sent; the server got %r" % sorted(page[0])
    return detail + "; the local server got X-WV2-Test: 1"


@test("navigation events: NavigationCompleted with IsSuccess")
def _():
    core, done = b[0].core, []
    def on_done(s, e):
        done.append((e.IsSuccess, str(e.WebErrorStatus)))
    core.NavigationCompleted += on_done
    try:
        core.NavigateToString("<title>nav</title>nav")
        assert pump_until(lambda: done, 15), "no NavigationCompleted"
    finally:
        core.NavigationCompleted -= on_done
    assert done[0][0], "IsSuccess false: %r" % (done[0],)
    return repr(done)


@test("document script: AddScriptToExecuteOnDocumentCreatedAsync runs on new pages")
def _():
    core = b[0].core
    t = core.AddScriptToExecuteOnDocumentCreatedAsync("window.__wv2test = 42;")
    assert pump_until(lambda: t.IsCompleted, 10), "task never completed"
    sid = t.Result
    b[0].load_html("<title>doc script</title>x")
    v = b[0].js("return window.__wv2test;")
    core.RemoveScriptToExecuteOnDocumentCreated(sid)
    assert v == "42", "got %r" % v
    return "ok"


@test("capture: CapturePreviewAsync gives a drawn picture")
def _():
    core = b[0].core
    b[0].load_html("<title>cap</title><body style='margin:0;background:#2a6'><h1 style='color:#fff'>capture</h1></body>")
    pump_until(lambda: False, 1)
    ms = System.IO.MemoryStream()
    from Microsoft.Web.WebView2.Core import CoreWebView2CapturePreviewImageFormat
    t = core.CapturePreviewAsync(CoreWebView2CapturePreviewImageFormat.Png, ms)
    assert pump_until(lambda: t.IsCompleted, 15), "capture never completed"
    assert not t.IsFaulted, "capture failed: %s" % t.Exception
    data = ms.ToArray()
    with open(os.path.join(DIR, "capture.png"), "wb") as f:
        f.write(bytearray(data))
    assert len(data) > 1000, "only %d bytes" % len(data)
    return "%d bytes, capture.png" % len(data)


@test("download: replaces an existing file; while that file is open the browser goes on")
def _():
    core, path, ops, notes = b[0].core, os.path.join(DIR, "downloads", "saved.txt"), [], []

    def starting(s, e):
        e.ResultFilePath = path
        e.Handled = True  # no download flyout
        ops.append(e.DownloadOperation)

    def download(text):
        # a new page each time: a page's second download without a click is held back
        b[0].load_html("<title>%s</title><body>x</body>" % text)
        n = len(ops)
        b[0].js("var a = document.createElement('a'); a.href = URL.createObjectURL(new Blob(['%s']));"
                "a.download = 'x.txt'; document.body.appendChild(a); a.click(); return 1;" % text)
        assert pump_until(lambda: len(ops) > n, 30), "DownloadStarting never came for " + text
        # InProgress to the end: the browser process is gone (Edge before patch 47)
        pump_until(lambda: str(ops[n].State) != "InProgress", 30)
        state = str(ops[n].State)
        return state if state != "Interrupted" else "Interrupted %s" % ops[n].InterruptReason

    def content():  # closed at once: IronPython leaves a plain open() to the garbage collector
        with open(path) as f:
            return f.read()

    if os.path.exists(path):
        os.remove(path)
    core.DownloadStarting += starting
    try:
        for text in ("first", "second"):
            state = download(text)
            assert state == "Completed" and content() == text, "%s: %s, file has %r" % (text, state, content())
        held = System.IO.FileStream(path, System.IO.FileMode.Open, System.IO.FileAccess.Read, System.IO.FileShare.ReadWrite)
        try:
            state = download("third")
        finally:
            held.Close()
        # Edge may not replace an open file; a browser that can has to replace all of it
        assert state != "InProgress", "file open: the download never ended (the browser crashed?)"
        want = "third" if state == "Completed" else "second"
        assert content() == want, "file open: %s, file has %r" % (state, content())
        notes.append("file open: %s, file has %r" % (state, want))
        b[0].load_html("<title>alive</title><body>x</body>")
        assert b[0].wv.DocumentTitle == "alive", "no page after it: title %r" % b[0].wv.DocumentTitle
        state = download("fourth")
        assert state == "Completed" and content() == "fourth", "closed again: %s, file has %r" % (state, content())
        left = [f for f in os.listdir(os.path.dirname(path)) if f != "saved.txt" and ":" not in f]
        assert not left, "left behind: %r" % left
    finally:
        try:
            core.DownloadStarting -= starting
        except Exception:  # the browser is gone: keep the failure above
            pass
    return "; ".join(notes)


@test("close and reopen: three WebViews in a row")
def _():
    b[0].close()
    pump_until(lambda: False, 1)
    times = []
    for i in range(3):
        t0 = time.time()
        x = Browser("WV2 reopen %d" % i)
        x.load_html("<title>r%d</title>reopen %d" % (i, i), 40)
        assert x.wv.DocumentTitle == "r%d" % i, "title %r" % x.wv.DocumentTitle
        x.close()
        pump_until(lambda: False, 1)
        times.append(round(time.time() - t0, 1))
    return "seconds per open: %r" % times


def screen_scale():
    """Pixels per Eto unit: the interface size (LogPixels). Rhino is DPI aware."""
    import ctypes
    return ctypes.windll.user32.GetDpiForSystem() / 96.0


class InputForm(object):
    """A form with a text box and a button above its content, to see that X key and button
    events still reach it: run.py presses a key in it and clicks the button at each step."""
    def __init__(self, title, content=None):
        self.title, self.clicks = title, [0]
        self.text, self.keys = ef.TextBox(Width=300), []
        self.text.KeyDown += lambda s, e: self.keys.append(e.KeyChar)
        self.button = ef.Button(Text="Click", Width=200, Height=60)
        self.button.Click += lambda s, e: self.clicks.__setitem__(0, self.clicks[0] + 1)
        top = ef.StackLayout(Orientation=ef.Orientation.Horizontal, Spacing=20, Padding=ed.Padding(20))
        top.Items.Add(ef.StackLayoutItem(self.button))
        top.Items.Add(ef.StackLayoutItem(self.text))
        layout = ef.TableLayout()
        layout.Rows.Add(ef.TableRow(ef.TableCell(top)))
        row = ef.TableRow(ef.TableCell(content or ef.Panel()))
        row.ScaleHeight = True
        layout.Rows.Add(row)
        self.form = ef.Form(Title=title, ClientSize=ed.Size(900, 650), Content=layout)
        self.form.Show()

    def check_input(self, step, need=(True, True), probe=None, xtree=False):
        """Has run.py press a key in the text box and click the button. The window's X event
        mask must select key and button events; the key and the click must arrive where
        need says so. With probe (a control), run.py also reads the screen's pixel at its
        centre. Returns (key came, click came, text, pixel)."""
        self.text.Text = ""
        self.clicks[0] = 0
        del self.keys[:]
        self.form.BringToFront()
        self.text.Focus()
        pump_until(lambda: False, 1)
        for f in ("ready", "done"):
            p = os.path.join(DIR, "input-%s.%s" % (step, f))
            if os.path.exists(p):
                os.remove(p)
        # Eto's screen coordinates, in pixels: the X root window's
        scale = screen_scale()
        loc = self.button.PointToScreen(ed.PointF(self.button.Width / 2.0, self.button.Height / 2.0))
        want = {"title": self.title, "x": int(loc.X * scale), "y": int(loc.Y * scale)}
        if probe is not None:
            at = probe.PointToScreen(ed.PointF(probe.Width / 2.0, probe.Height / 2.0))
            want["probe"] = [int(at.X * scale), int(at.Y * scale)]
        if xtree:
            want["xtree"] = True
        ready = os.path.join(DIR, "input-%s.ready" % step)
        with open(ready + ".tmp", "w") as f:
            json.dump(want, f)
        os.rename(ready + ".tmp", ready)
        done = os.path.join(DIR, "input-%s.done" % step)
        assert pump_until(lambda: os.path.exists(done), 60), "run.py never sent the input"
        pump_until(lambda: self.clicks[0] > 0 and "w" in self.keys, 5)
        with open(done) as f:
            sent = json.load(f)
        assert sent.get("window"), "run.py found no X window titled %r (visible %s); X windows:\n%s" % (
            self.title, self.form.Visible, sent.get("tree"))
        key, click = "w" in self.keys, self.clicks[0] > 0
        text = "%s: key %s, click %s, X event mask %s" % (step, "came" if key else "lost",
                                                         "came" if click else "lost", sent.get("mask"))
        if probe is not None:
            text += ", page pixel %s" % (sent.get("pixel"),)
        assert sent.get("keys") and sent.get("buttons") and (key or not need[0]) and (click or not need[1]), text
        return key, click, text, sent.get("pixel")


@test("dock and float: windows a WebView moves into still take keys and clicks, and re-docked it shows")
def _():
    # As Rhino docks a panel: the window holding a WebView becomes a child of another
    # window, then a top-level window again. Each time the WebView's X window moves to
    # the X window of its new top-level window (patch 38), which must keep its input.
    # Then as docking frameworks dock a floating pane back (Revit's): the window moves from
    # a frame window of its own to the dock and the frame is destroyed at once, before the
    # WebView's X window had its turn to follow; the page must still show in the dock.
    import ctypes
    user32 = ctypes.windll.user32
    GWL_STYLE, WS_CHILD, WS_POPUP, WS_CAPTION, WS_THICKFRAME = -16, 0x40000000, 0x80000000, 0xC00000, 0x40000
    user32.GetWindowLongW.restype = ctypes.c_long
    signed = lambda v: ctypes.c_long(v - (1 << 32) if v >= 1 << 31 else v)
    wv = ef.WebView()
    loaded = []
    wv.DocumentLoaded += lambda s, e: loaded.append(1)
    src = dst = frame = h = style = None
    blue = lambda px: px is not None and px[2] > 150 and px[0] < 110  # the page's #36c
    docked = [False]
    masks = []
    px_of = lambda v: int(round(v * screen_scale()))

    def dump_windows(top, name):
        # every window below top, with its owner, class and styles (for a page that went black)
        from ctypes import wintypes
        user32.GetWindowLongW.restype = ctypes.c_long
        lines = []
        def walk(hwnd, depth):
            hv = ctypes.c_void_p(hwnd)  # (a plain int would go as a 32-bit int)
            pid, cls, rc = wintypes.DWORD(), ctypes.create_unicode_buffer(256), wintypes.RECT()
            tid = user32.GetWindowThreadProcessId(hv, ctypes.byref(pid))
            user32.GetClassNameW(hv, cls, 256)
            user32.GetWindowRect(hv, ctypes.byref(rc))
            lines.append("%s%08x pid %d tid %d %-36s style %08x exstyle %08x rect %d,%d-%d,%d visible %d" % (
                "  " * depth, hwnd or 0, pid.value, tid, cls.value,
                user32.GetWindowLongW(hv, -16) & 0xFFFFFFFF, user32.GetWindowLongW(hv, -20) & 0xFFFFFFFF,
                rc.left, rc.top, rc.right, rc.bottom, user32.IsWindowVisible(hv)))
            child = user32.GetWindow(hv, 5)  # GW_CHILD
            while child:
                walk(child, depth + 1)
                child = user32.GetWindow(child, 2)  # GW_HWNDNEXT
        user32.GetWindow.restype = ctypes.c_void_p
        user32.GetWindow.argtypes = [ctypes.c_void_p, ctypes.c_uint]
        walk(top.value, 0)
        with open(os.path.join(DIR, name), "w") as f:
            f.write("\n".join(lines) + "\n")

    def page_shows(form, step, px, text):
        # a page that shows late passes, with a note
        if blue(px):
            return
        pump_until(lambda: False, 5)
        later = form.check_input(step + "-later", need, probe=wv)[3]
        if blue(later):
            masks.append("%s: the page came after 5 s more" % step)
            return
        assert False, "the page is gone from the %s WebView: %s; 5 s later %s" % (step, text, later)
    try:
        src = InputForm("WV2 dock source", wv)
        wv.LoadHtml("<title>dock</title><body style='background:#36c'><h1>docked WebView</h1></body>")
        assert pump_until(lambda: loaded, 60), "DocumentLoaded never came"
        dst = InputForm("WV2 dock target")
        # Before docking: what reaches a form here at all. Rhino 9 delivers no input to forms
        # while the Script Editor runs this script, so there only the X event masks are checked.
        k, c, t, _ = src.check_input("before", need=(False, False), probe=wv)
        masks.append(t)
        need = (k, c)
        if Rhino.RhinoApp.Version.Major < 9:
            assert k and c, "no input reaches a form before docking, so the steps below would show nothing: " + t
        elif not (k and c):
            masks.insert(0, "NOT CHECKED: whether %s still arrive (Rhino 9 gives a script's forms none)" % (
                " and ".join(n for n, came in (("keys", k), ("clicks", c)) if not came)))
        h, host = ctypes.c_void_p(int(src.form.NativeHandle.ToInt64())), ctypes.c_void_p(
            int(dst.form.NativeHandle.ToInt64()))
        style = user32.GetWindowLongW(h, GWL_STYLE) & 0xFFFFFFFF
        user32.SetWindowLongW(h, GWL_STYLE, signed((style & ~(WS_POPUP | WS_CAPTION | WS_THICKFRAME)) | WS_CHILD))
        docked[0] = True
        assert user32.SetParent(h, host), "SetParent into the target failed"
        user32.SetWindowPos(h, None, 0, px_of(120), px_of(880), px_of(500), 0x0040 | 0x0004)  # SWP_SHOWWINDOW | SWP_NOZORDER
        pump_until(lambda: False, 2)
        k, c, t, px = dst.check_input("docked", need, probe=wv)
        masks.append(t)
        page_shows(dst, "docked", px, t)
        # the style first, so Wine sees a top-level style when it makes the X window
        user32.SetWindowLongW(h, GWL_STYLE, signed(style))
        user32.SetParent(h, None)
        docked[0] = False
        user32.SetWindowPos(h, None, 100, 100, px_of(900), px_of(700), 0x0040 | 0x0004 | 0x0020)  # | SWP_FRAMECHANGED
        pump_until(lambda: False, 2)
        k, c, t, px = src.check_input("floated", need, probe=wv)
        masks.append(t)
        page_shows(src, "floated", px, t)
        assert wv.ExecuteScript("return document.title") == "dock", "the WebView lost its page"
        # Minimized and restored by the program: the window manager maps the X window only after
        # the browser has shown its last frame again (patch 41), and Wine cuts a page of
        # WebView2-Linux away while minimized and must give it its area back (patch 34; a window
        # manager slow to show a floated window does the same). Without patch 41 Edge's page
        # often stays black, not each time: several restores. A black page is reported at the
        # end; a resize brings it back for the steps below.
        restored = []
        def minimize_restore(gap, change=None):
            user32.ShowWindow(h, 6)  # SW_MINIMIZE
            pump_until(lambda: False, gap)
            assert user32.IsIconic(h), "the floated window was not minimized"
            if change:
                wv.ExecuteScript("document.body.style.background='%s'; return 1" % change)
                pump_until(lambda: False, 1.5)
            user32.ShowWindow(h, 9)  # SW_RESTORE
            pump_until(lambda: False, 2)
        def resize():
            user32.SetWindowPos(h, None, 0, 0, px_of(src.form.Width) + 1, px_of(src.form.Height), 0x0002 | 0x0004)  # NOMOVE | NOZORDER
            pump_until(lambda: False, 2)
        # WV2_RESTORES=10: ten times as many, for a fault that comes rarely
        for n, gap in enumerate((2, 0.1, 0.5, 1) * int(os.environ.get("WV2_RESTORES") or 1)):
            minimize_restore(gap)
            step = "restored-%d" % (n + 1)
            k, c, t, px = src.check_input(step, need, probe=wv)
            masks.append(t)
            try:
                page_shows(src, step, px, t)
            except AssertionError as e:
                restored.append(str(e))
                resize()
        # a page that changes while minimized: the new one shows after the restore, not the old
        minimize_restore(1, "#393")
        k, c, t, px = src.check_input("restored-changed", need, probe=wv)
        masks.append(t)
        green = lambda px: px is not None and px[1] > 130 and px[2] < 110
        if not green(px):
            pump_until(lambda: False, 5)
            later = src.check_input("restored-changed-later", need, probe=wv)[3]
            if not green(later):
                restored.append("the page changed while minimized doesn't show: %s; 5 s later %s" % (t, later))
                resize()
        wv.ExecuteScript("document.body.style.background='#36c'; return 1")
        pump_until(lambda: False, 1)
        # floated in a frame window of its own
        frame = InputForm("WV2 float frame")
        fhost = ctypes.c_void_p(int(frame.form.NativeHandle.ToInt64()))
        user32.SetWindowLongW(h, GWL_STYLE, signed((style & ~(WS_POPUP | WS_CAPTION | WS_THICKFRAME)) | WS_CHILD))
        docked[0] = True
        assert user32.SetParent(h, fhost), "SetParent into the frame failed"
        user32.SetWindowPos(h, None, 0, px_of(120), px_of(880), px_of(500), 0x0040 | 0x0004)
        pump_until(lambda: False, 2)
        k, c, tf, framed = frame.check_input("framed", need, probe=wv)
        masks.append(tf)
        # docked back, the frame closed at once
        assert user32.SetParent(h, host), "SetParent back into the dock failed"
        frame.form.Close()
        frame = None
        user32.SetWindowPos(h, None, 0, px_of(120), px_of(880), px_of(500), 0x0040 | 0x0004)
        pump_until(lambda: False, 2)
        k, c, t, redocked = dst.check_input("re-docked", need, probe=wv)
        masks.append(t)
        assert wv.ExecuteScript("return document.title") == "dock", "the WebView lost its page"
        assert blue(framed), "; ".join(restored + ["the page did not show in the frame either (setup): " + tf])
        if not blue(redocked):  # what it takes to come back: time, or a repaint
            pump_until(lambda: False, 5)
            later = dst.check_input("re-docked-later", need, probe=wv)[3]
            user32.RedrawWindow(h, None, None, 0x0185)  # RDW_INVALIDATE | ERASE | ALLCHILDREN | UPDATENOW
            pump_until(lambda: False, 3)
            redrawn = dst.check_input("re-docked-redrawn", need, probe=wv, xtree=True)[3]
            try:  # a diagnostic only
                dump_windows(host, "windows-re-docked.txt")
            except Exception as e:
                masks.append("window dump failed: %s" % e)
            user32.SetWindowPos(h, None, 1, px_of(120) + 1, 0, 0, 0x0001 | 0x0004 | 0x0010)  # NOSIZE | NOZORDER | NOACTIVATE
            pump_until(lambda: False, 3)
            moved = dst.check_input("re-docked-moved", need, probe=wv)[3]
            user32.SetWindowPos(h, None, 0, px_of(120), 0, 0, 0x0001 | 0x0004 | 0x0010)
            user32.SetWindowPos(host, None, 0, 0, px_of(dst.form.Width) + 1, px_of(dst.form.Height), 0x0002 | 0x0004)  # NOMOVE | NOZORDER
            pump_until(lambda: False, 3)
            resized = dst.check_input("re-docked-resized", need, probe=wv)[3]
            # with 38 v2 and v3 Edge's page stayed black here, until the dock was resized (README.md)
            assert False, ("the page is gone from the re-docked WebView: %s; 5 s later %s; redrawn %s; "
                           "form moved 1 px %s; dock 1 px wider %s" % (t, later, redrawn, moved, resized))
        assert not restored, "; ".join(restored)
    finally:
        if docked[0]:  # a failed docked step: make it a top-level form again before closing
            user32.SetWindowLongW(h, GWL_STYLE, signed(style))
            user32.SetParent(h, None)
        for f in (src, dst, frame):
            if f:
                f.form.Close()
    return "; ".join(masks)


save(done=True)

# UI steps: Rhino's own web panels, opened by their commands; run.py takes a screenshot
# of each, then writes step-<name>.done.
def ui_step(name, command, settle=12):
    for f in ("ready", "done"):
        p = os.path.join(DIR, "step-%s.%s" % (name, f))
        if os.path.exists(p):
            os.remove(p)
    Rhino.RhinoApp.RunScript(command, False)
    pump_until(lambda: False, settle)
    open(os.path.join(DIR, "step-%s.ready" % name), "w").close()
    pump_until(lambda: os.path.exists(os.path.join(DIR, "step-%s.done" % name)), 120)

ui_step("script-editor", "_ScriptEditor")
ui_step("command-help", "_CommandHelp")
ui_step("web-browser", "_WebBrowser")
open(os.path.join(DIR, "ui.done"), "w").close()
