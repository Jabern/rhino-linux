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
| close and reopen | three WebViews opened and closed in a row |

Then it opens Rhino's own web panels, the **Script Editor**, **Command Help** and
the **Web Browser** panel, and `run.py` takes a screenshot of each. It also checks
that only the chosen browser runs (`wv2host` or `msedgewebview2.exe`) and that
Rhino wrote no crash log.

Results go to `out/rhino<version>-<mode>/`: `summary.json`, the screenshots,
`capture.png`, Rhino's log and, for WebView2-Linux, `wv2host.log`. Look at the
screenshots: a panel that opens but stays empty passes the other checks.

Not covered: signing in to a Rhino account (it needs a real account), printing,
and Rhino 9's RhinoAI panel.
