# Rhino WebView2 tests

Checks Rhino 8 and 9's embedded browser with each launcher choice:
`RHINO_WEBVIEW=native` (WebView2-Linux) and `RHINO_WEBVIEW=edge` (Microsoft's Edge
WebView2 in the prefix).

```bash
tests/webview2/run_all.sh R8_PREFIX R9_PREFIX [WINE]
tests/webview2/run.py --version 8 --mode native --prefix R8_PREFIX [--wine WINE]
```

Use test copies of the prefixes. Each run starts Rhino on a hidden headless GNOME
screen (mutter), so the desktop is left alone, and stops it with `wineserver -k` at
the end; never with another Rhino running. Rhino runs `rhino_wv2_tests.py` as a
startup command (Options › General › "Run these commands every time Rhino starts"):
`_-RunPythonScript` in Rhino 8, `_-ScriptEditor _Run` in Rhino 9. The suite adds it
to the prefix's settings file for the run and puts the file back as it was.

`rhino_wv2_tests.py` runs inside Rhino (IronPython) and tests the browser through
Eto's `WebView`, the control Rhino's panels use, and its `CoreWebView2`:

| Test | Checks |
|---|---|
| open | an HTML string loads, title read back |
| script | `ExecuteScript` values as Edge returns them |
| local file | a `file:///C:/` page loads and reports its C: address |
| network | https://www.rhino3d.com/ loads |
| cancel | a navigation cancelled in `DocumentLoading` doesn't hang the next one |
| core | `CoreWebView2` version and settings |
| web message | `chrome.webview.postMessage` reaches .NET as JSON |
| resource filter | `WebResourceRequested` serves a page from .NET |
| filter http\*://\*, handler does nothing | with a `WebResourceRequested` filter for `http*://*` on every resource type (as Revit's Account Details dialog adds), https://www.rhino3d.com/ still loads from the network |
| filter http\*://\*, deferral | the same, with a handler that takes a deferral and completes it at least 0.2 s later; then a page from a local test server on 127.0.0.1, held 1 s: the server must get its request only after `Complete()` |
| filter http\*://\*, request header | the same, with a handler that adds a request header; then a page from the local test server, which must receive the header |
| navigation events | `NavigationCompleted` with `IsSuccess` |
| document script | `AddScriptToExecuteOnDocumentCreatedAsync` runs on new pages |
| capture | `CapturePreviewAsync` returns a picture |
| download | a file the page makes is saved where the application says (`DownloadStarting`), and again over that file; while a program has the old file open the download may fail, but the browser goes on and the old file stays (Edge crashed there without patch 47); closed, it is replaced again, and nothing is left beside it |
| close and reopen | three WebViews opened and closed in a row |
| dock and float | a form holding a WebView is made a child of another form (as Rhino docks a panel), then a top-level form again; before, docked and floated, the form it is in must still select key and button events on its X window, and get a key press and a click sent by `run.py` with `xdotool` if they reached it before docking (Rhino 8; Rhino 9 delivers no input to forms while its Script Editor runs the tests, so there only the event masks are checked). Floated, the form is also minimized and restored four times, and the page must show again each time; then the page changes its colour while minimized, and the new one must show after the restore. Without patch 41 Edge's page often stays black at these steps. Then, as docking frameworks dock a floating pane back (Revit's): the form is put in a frame form of its own, moved back into the target with `SetParent`, and the frame is closed at once; the page (blue) must still show in the WebView (`run.py` reads the screen pixel at its centre). Fails with 1.5.38's patch 38 (v1, input) and with 1.5.43's (v2, page gone). With Edge the re-docked page stayed black with v2 and v3 (fixed by v4); a page that is not there at docked or floated passes if it is there 5 s later (with a note); a re-docked one fails, and the test first checks it again 5 s later, redraws the window, moves the form 1 px and makes the dock 1 px wider, and the test saves the window list (`windows-re-docked.txt`) and `run.py` the X window tree (`input-re-docked-redrawn.xtree.txt`) before it fails |

Then it opens Rhino's own web panels, the **Script Editor**, **Command Help** and
the **Web Browser** panel, and `run.py` takes a screenshot of each. It also checks
that only the chosen browser runs (`wv2host` or `msedgewebview2.exe`) and that
Rhino wrote no crash log.

Results go to `out/rhino<version>-<mode>/`: `summary.json`, the screenshots,
`capture.png`, Rhino's log and, for WebView2-Linux, `wv2host.log`. Look at the
screenshots: a panel that opens but stays empty passes the other checks.

On the hidden screen mutter takes the X focus back after each key, and its pointer
clicks don't reach Wine: `run.py` activates the window before each of its (up to three) key presses, and sends
the click to the window (`xdotool click --window`), which X delivers only when the
window selects button events, as for a real click.

Not covered: signing in to a Rhino account (it needs a real account), printing,
and Rhino 9's RhinoAI panel.
