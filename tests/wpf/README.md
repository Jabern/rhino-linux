# WPF 3D window test

Checks a WPF window with a `Viewport3D` inside Rhino 8 or 9, as plug-ins such as
Octopus open ([issue #16](https://github.com/Jabern/rhino-linux/issues/16)): a lit red
box on a gray background, screenshotted after it opens, is maximized, restored,
minimized and restored, and resized. A step passes when the box shows and the window
is neither all white nor all black.

```bash
tests/wpf/run_wpf3d.py --version 9 --prefix PREFIX [--wine WINE] [--d3d9 native|builtin] [--wpf hardware|software]
```

`--d3d9 builtin` uses Wine's d3d9 instead of DXVK's for the run (`WINEDLLOVERRIDES`);
`--wpf` is the launcher's `RHINO_WPF`. Use a test copy of a prefix: Rhino runs on a
hidden headless GNOME screen, as in `tests/webview2`, and is stopped with
`wineserver -k` at the end. Results go to `out/` (or `--out`): `summary.json` and the
screenshots.

Results with runtime v1.5.37 and DXVK 2.4, Rhino 9.1, RTX 3070 (2026-12-21):

| d3d9 | WPF | Result |
|---|---|---|
| DXVK 2.4 | GPU | box shown in every step |
| DXVK 2.4 | software | window white in every step; WPF's render thread fails (0x88980406) |
| Wine's builtin | GPU | black when it opens, box shown after the first resize |
| DXVK 2.4 + patch 39 | software | Rhino 9: box shown in every step (4 of 4 runs). Rhino 8: hangs when the window opens (2 of 2); the UI thread waits in `CMilChannel::WaitForNextMessage` while WPF's render thread is idle in `CPartitionManager::GetWork` |

In software, WPF draws 3D through a Direct3D 9 software device (`D3DDEVTYPE_SW` with
`RGB9Rast_2.dll`), which Wine doesn't have, so 3D views stay white. Patch 39 (branch `wpf-software-3d`) adds a builtin `RGB9Rast.dll`.
