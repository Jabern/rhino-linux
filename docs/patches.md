# Wine Patches Reference

This repository keeps 51 patches against Wine 12.0-rc1 to run McNeel Rhinoceros 8 and Rhino 9 (and Rhino 7 and 5) on Linux, under X11 or Xwayland. Patches that fix the same feature are one patch; each section below says what was wrong, what the patch does, and how it was checked.

Until 1.5.9 there were 54 patches. 1.5.11 merged follow-ups into the patch they follow up, and removed eight patches that had no effect for Rhino or worked against Windows' behavior: see [Removed in 1.5.11](#removed-in-1511) and [Old numbers](#old-numbers).

---

## Patch Index

| # | Patch | Subsystem | Description |
|---|---|---|---|
| 02 | [`02-win32u-menu-alpha-bitmaps`](../patches/02-win32u-menu-alpha-bitmaps.patch) | `win32u` | Menu icons with an alpha channel |
| 03 | [`03-dcomp-dxgi-gpu-composition`](../patches/03-dcomp-dxgi-gpu-composition.patch) | `dcomp`, `dxgi`, `wined3d` | DirectComposition on the GPU (WebView2) |
| 04 | [`04-msvcp-throw-cpp-error`](../patches/04-msvcp-throw-cpp-error.patch) | `msvcp90` | `_Throw_Cpp_error` |
| 05 | [`05-wbemprox-iwbemservices-marshal`](../patches/05-wbemprox-iwbemservices-marshal.patch) | `wbemprox` | `IWbemServices` across apartments |
| 06 | [`06-ncrypt-ecdsa-p256`](../patches/06-ncrypt-ecdsa-p256.patch) | `ncrypt` | ECDSA P-256 signature length for Cloud Zoo sign-in |
| 07 | [`07-x11-child-window-composition`](../patches/07-x11-child-window-composition.patch) | `winex11.drv`, `win32u`, `server` | Child windows composed into their top-level window |
| 08 | [`08-gdiplus-flatten-s-curve-beziers`](../patches/08-gdiplus-flatten-s-curve-beziers.patch) | `gdiplus` | Curved Grasshopper wires |
| 09 | [`09-mshtml-show-html-dialog`](../patches/09-mshtml-show-html-dialog.patch) | `mshtml`, `ieframe` | HTML dialogs for `Rhino.HtmlBox` |
| 10 | [`10-x11-follow-wm-frame`](../patches/10-x11-follow-wm-frame.patch) | `winex11.drv` | Title bar height and placement from the window manager's frame |
| 11 | [`11-x11-wm-class-from-env`](../patches/11-x11-wm-class-from-env.patch) | `winex11.drv` | One taskbar entry per Rhino version |
| 12 | [`12-x11-pointer-warps-while-dragging`](../patches/12-x11-pointer-warps-while-dragging.patch) | `winex11.drv` | Rotating and panning when pointer warps are refused |
| 13 | [`13-server-refuse-sibling-pid-namespaces`](../patches/13-server-refuse-sibling-pid-namespaces.patch) | `server`, `ntdll` | One wineserver per PID namespace |
| 14 | [`14-opengl-alpha-window-formats`](../patches/14-opengl-alpha-window-formats.patch) | `winex11.drv`, `win32u`, `opengl32` | Antialiasing in OpenGL viewports |
| 15 | [`15-faster-startup`](../patches/15-faster-startup.patch) | `dwrite`, `ws2_32`, `kernelbase`, `combase`, `ntdll` | Rhino 8 ready in 6.4 s instead of 12.6 s |
| 16 | [`16-x11-no-focus-steal-from-background`](../patches/16-x11-no-focus-steal-from-background.patch) | `winex11.drv` | Background windows don't take the focus |
| 17 | [`17-win32u-vulkan-acquire-stall`](../patches/17-win32u-vulkan-acquire-stall.patch) | `win32u` | Vulkan acquires don't wait for ever |
| 18 | [`18-client-surfaces-follow-resizes`](../patches/18-client-surfaces-follow-resizes.patch) | `winex11.drv`, `win32u` | GL/Vulkan surfaces follow resizes |
| 19 | [`19-uxtheme-report-theme-with-classic-controls`](../patches/19-uxtheme-report-theme-with-classic-controls.patch) | `uxtheme` | WPF's Windows 10/11 styles in dark mode |
| 20 | [`20-riched20-line-scroll-by-row-height`](../patches/20-riched20-line-scroll-by-row-height.patch) | `riched20` | Command history scrolls by its rows |
| 21 | [`21-monitors`](../patches/21-monitors.patch) | `win32u`, `winex11.drv` | Monitor offsets and work areas, primary monitor and DPI |
| 22 | [`22-shell32-iextractimage`](../patches/22-shell32-iextractimage.patch) | `shell32`, `combase`, `include` | Material previews in the Libraries panel |
| 23 | [`23-win32u-kbd-layout-without-custom-lcid`](../patches/23-win32u-kbd-layout-without-custom-lcid.patch) | `win32u`, `user32` | Typing with a locale Windows has no LCID for |
| 24 | [`24-faster-technical-display-mode`](../patches/24-faster-technical-display-mode.patch) | `ntdll`, `win32u`, `user32`, `include` | Technical display mode in Rhino 7 |
| 25 | [`25-ntdll-srw-release-without-waiters`](../patches/25-ntdll-srw-release-without-waiters.patch) | `ntdll` | Releasing shared locks nobody waits for |
| 26 | [`26-msvcrt-qsort-word-swap`](../patches/26-msvcrt-qsort-word-swap.patch) | `msvcrt` | Faster `qsort` swaps |
| 27 | [`27-win32u-surface-switch-keeps-gl-vulkan-frames`](../patches/27-win32u-surface-switch-keeps-gl-vulkan-frames.patch) | `win32u` | Dialogs drawn whole when they open |
| 28 | [`28-opengl32-ignore-sentinel-shader-names`](../patches/28-opengl32-ignore-sentinel-shader-names.patch) | `opengl32` | No error when deleting shader or program names 0 and ~0 |
| 29 | [`29-vcomp-static-loop-wrap`](../patches/29-vcomp-static-loop-wrap.patch) | `vcomp` | 32-bit static OpenMP loop counts with extreme bounds |
| 30 | [`30-winex11-unmanage-captionless-popups`](../patches/30-winex11-unmanage-captionless-popups.patch) | `winex11.drv` | Rhino 9's autocomplete list stays under the command line |
| 31 | [`31-win32u-layered-window-client-surfaces`](../patches/31-win32u-layered-window-client-surfaces.patch) | `win32u` | Rhino 9's popup toolbars and tooltips aren't black |
| 32 | [`32-crypt32-utf16-base64-certificates`](../patches/32-crypt32-utf16-base64-certificates.patch) | `crypt32` | Plug-ins with Cloud Zoo licenses (VisualARQ) get their license |
| 33 | [`33-ntdll-exact-name-finds-hidden-folders`](../patches/33-ntdll-exact-name-finds-hidden-folders.patch) | `ntdll` | Rhino 9 opens models from the prefix's `drive_c` given on the command line |
| 34 | [`34-winex11-native-child-windows`](../patches/34-winex11-native-child-windows.patch) | `winex11.drv` | WebView2-Linux draws inside Rhino's windows |
| 35 | [`35-win32u-gpu-memory-size-dword`](../patches/35-win32u-gpu-memory-size-dword.patch) | `win32u` | WPF renders on the GPU when it has more than 4 GiB |
| 36 | [`36-ntdll-getprocaddress-without-loader-lock`](../patches/36-ntdll-getprocaddress-without-loader-lock.patch) | `ntdll` | `GetProcAddress` doesn't wait for the loader lock |
| 37 | [`37-ntdll-loader-lock-thread-exit`](../patches/37-ntdll-loader-lock-thread-exit.patch) | `ntdll` | Exiting threads don't wait forever for the loader lock |
| 38 | [`38-winex11-child-x-windows-follow-setparent`](../patches/38-winex11-child-x-windows-follow-setparent.patch) | `winex11.drv` | Web panels don't go blank when docked or floated, the window they go to keeps its keys and clicks (v2), a panel docked back from a floating window keeps its page (v3), and so does Edge's (v4) |
| 39 | [`39-rgb9rast-wpf-software-3d`](../patches/39-rgb9rast-wpf-software-3d.patch) | `rgb9rast` | WPF draws 3D in software mode: plug-ins' 3D views (Octopus) aren't white, and Rhino 8 doesn't hang on them |
| 40 | [`40-opengl32-color-index-bitmap-formats`](../patches/40-opengl32-color-index-bitmap-formats.patch) | `opengl32` | VisualARQ's Hidden display mode prints as vector |
| 41 | [`41-winex11-other-processes-frames-after-restore`](../patches/41-winex11-other-processes-frames-after-restore.patch) | `winex11.drv`, `win32u` | Edge's pages don't stay black after a window is minimized and restored |
| 42 | [`42-comctl32-listview-clicks-header-order`](../patches/42-comctl32-listview-clicks-header-order.patch) | `comctl32` | Rhino 7's toolbar check boxes can be clicked, and its layer popup isn't garbled |
| 43 | [`43-uxtheme-tooltip-fill-color`](../patches/43-uxtheme-tooltip-fill-color.patch) | `uxtheme` | Rhino 7's tooltips aren't black |
| 44 | [`44-server-terminate-process-in-job`](../patches/44-server-terminate-process-in-job.patch) | `server` | `rhino-linux --stop` doesn't crash the wineserver, which lost the last settings and left a process behind |
| 45 | [`45-comctl32-listview-subitem-clicks`](../patches/45-comctl32-listview-subitem-clicks.patch) | `comctl32` | The icons in Rhino 7's layer popup can be clicked |
| 46 | [`46-dwrite-natural-text`](../patches/46-dwrite-natural-text.patch) | `dwrite` | Letters in WPF panels don't run together, and mixed text modes don't crash Rhino |
| 47 | [`47-winex11-xdnd-deferred-drop`](../patches/47-winex11-xdnd-deferred-drop.patch) | `winex11.drv` | Drag-and-drop dialogs (Grasshopper's Unrecognized Objects) stay responsive |
| 48 | [`48-gdiplus-close-path-figures`](../patches/48-gdiplus-close-path-figures.patch) | `gdiplus` | The left edge of Grasshopper's component capsules is drawn |
| 49 | [`49-gdiplus-round-line-joins`](../patches/49-gdiplus-round-line-joins.patch) | `gdiplus` | Round line joins are round, not bevelled |
| 50 | [`50-gdiplus-dash-caps`](../patches/50-gdiplus-dash-caps.patch) | `gdiplus` | Round and triangular dash caps on dashed wires |
| 51 | [`51-gdiplus-compound-pens`](../patches/51-gdiplus-compound-pens.patch) | `gdiplus` | Grasshopper list and tree wires keep their parallel bands |
| 52 | [`52-server-child-takes-pending-parent-update`](../patches/52-server-child-takes-pending-parent-update.patch) | `server` | VisualARQ's side panels aren't black the first time they open |

---

## Patch Details

### Patch 02: Menu Icons With an Alpha Channel
- **Subsystem**: `dlls/win32u/menu.c`
- **Problem**: Wine copied menu item bitmaps (`hbmpItem`) opaque. Rhino 9's menus (File, the viewport title menu, ...) use 32-bit icons with an alpha channel, and showed them in black squares.
- **Solution**: a 32-bit DIB section with an alpha channel is drawn with `AlphaBlend`, other bitmaps as before. Checked in Rhino 9: the menus match the patched runtime pixel for pixel, and have black squares without the patch. Rhino 8's menus have no icons.

### Patch 03: DirectComposition Composed on the GPU
- **Subsystem**: `dlls/dcomp`, `dlls/dxgi` (`composition.c`, new), `dlls/wined3d`, `include/dcomp.idl`
- **Problem**: Edge WebView2 (Chromium 116), which draws Rhino 8's Script Editor, Rhino 9's panels and the Cloud Zoo sign-in, only uses DirectComposition when `IDCompositionDevice3` exists, and otherwise falls back to slow software compositing. Wine's dcomp had no composition.
- **Solution**: `CreateSwapChainForComposition` creates a windowless swap chain of D3D11 textures; dcomp implements devices up to `IDCompositionDevice3`, visuals, surfaces and virtual surfaces, transforms, clips, effect groups and animations, with pending state frozen by `Commit`. The compositor draws each target's committed visual tree into a swap chain of the target window with D3D11, one textured quad per visual, and composes again on each present. Frames survive `ResizeBuffers` until the next present.
- **History**: until 1.5.9 this was three patches: 06 copied every frame from the GPU into a DIB and drew it with GDI, 07 guarded that against hidden targets, and 29 replaced both. Merged, the code 29 removed again is gone.

### Patch 04: `_Throw_Cpp_error`
- **Subsystem**: `dlls/msvcp90/exception.c`; `msvcp110`, `msvcp120`, `msvcp140`, `msvcp_win` specs
- **Problem**: `std::_Throw_Cpp_error`, with which the MSVC STL throws `std::system_error` (a failed lock or thread start, ...), was a stub. RhinoCore.dll and many of Rhino's plug-ins import it from `msvcp140`, and the Rhino prefixes load Wine's `msvcp140`.
- **Solution**: it throws `std::system_error` with the error code MSVC maps each case to.

### Patch 05: `IWbemServices` Across Apartments
- **Subsystem**: `dlls/wbemprox/services.c`, with a test
- **Problem**: Rhino 8 asks `IWbemServices` for `IMarshal` while it starts (seen with `WINEDEBUG=+wbemprox`), to use it from another apartment. Wine's had no marshaler, so the call failed with `E_NOINTERFACE`.
- **Solution**: `IWbemServices` aggregates the free-threaded marshaler; the test uses it from an STA thread.

### Patch 06: ECDSA P-256 Keys
- **Subsystem**: `dlls/ncrypt/main.c`
- **Problem**: Cloud Zoo sign-in uses ECDSA P-256 keys. Wine 12.0-rc1 can import the keys and reports their algorithm and key length, but still omits the signature length.
- **Solution**: retain the 64-byte signature length on ECDSA P-256 key objects and use upstream Wine for import.

### Patch 07: Child Windows Composed Into Their Top-Level Window
- **Subsystem**: `dlls/winex11.drv` (`init.c`, `window.c`, `event.c`, `bitblt.c`, `xrender.c`, `mouse.c`), `dlls/win32u` (`window.c`, `vulkan.c`, `dce.c`), `server/window.c`, `server/protocol.def`, `configure.ac` (Xdamage)
- **Problem**: Rhino's viewports and WPF panels are GL or Vulkan child windows, which Wine renders into offscreen X windows and copies into the top-level window; WebView2 puts windows of Edge's processes inside Rhino's; WPF and WebView2 use layered child windows. Wine copied an offscreen surface right after the present, when the X server often still held black; it took any damage of a window as a frame for all its surfaces, so WPF menus and popups (the Options menu of Rhino 9's sign-in window) came up black; resized, restored or exposed windows were black until the next frame; offscreen windows outside their top-level window were paced by Xwayland at about 60 Hz whatever the monitor (Rhino's viewports ran at 59 fps on a 144 Hz display, 147 fps on Windows); windows of other processes weren't told when an ancestor in Rhino moved or was shown, weren't clipped to their ancestors and were drawn over (Script Editor panels grey when switching tabs, black while resizing), and Rhino asked the wineserver 41,000 times a second for their parents and siblings.
- **Solution**:
  - A surface is shown once its first frame has landed, copied on its XDamage event, and a damage event counts as a frame only for the surface it is for, once the application presented to it.
  - While a surface is resized its last frame is shown stretched; on `Expose` every surface's last frame is put back at once; a minimized window's last frames are kept in pixmaps and shown again on restore.
  - Offscreen surfaces live in an invisible, input-transparent window inside their top-level window, so Xwayland paces them at the monitor's rate.
  - Layered child windows get X windows of their own, parented to the nearest ancestor with one; drawing between drawables of different depths goes through the DIB engine.
  - Child windows of other processes below a window that moves or is shown are updated and show their last frame again; what the descendants of a transparent window draw with a pixel format is left out of the parent's visible region; the window tree is published in shared memory.
  - X windows of child windows are placed and clipped in real pixels, not in the units of the program that owns them: with an interface size above 100 %, WebView2-Linux's window in a program that isn't DPI aware was misplaced and cut off (from WebView2-Linux v0.3).
- **Measured**: Rhino 8 on KDE Wayland: restoring a minimized window went from about 510 ms of black to 25 ms; Rhino 9 on Cinnamon: restore 370 ms to 0 ms, maximize 1523 ms to 750 ms. Viewports at 137-149 fps with vsync on a 144 Hz display instead of 59.
- **History**: until 1.5.9: 04 (in part), 08, 18, 23, 25, 26, 30, 33 and 35. In 1.5.11 the full-window redraws 18 added on swap chain recreation, `VK_ERROR_OUT_OF_DATE_KHR` and maximize are gone: patch 18 repaints a window after its first present at a new size, which is what fixed maximized viewports (checked in Rhino 9: no black area 250 ms after maximizing a viewport, nor after restoring, maximizing or unminimizing the window). 04's rewrite of `text/uri-list` parsing (drag and drop) is gone too: upstream reads CRLF lists, as the format requires, and there was no report of a problem.

### Patch 08: Curved Grasshopper Wires
- **Subsystem**: `dlls/gdiplus/graphicspath.c`
- **Reported by**: [eqeka](https://github.com/eqeka), who found that Grasshopper wires were drawn straight.
- **Problem**: Grasshopper draws every wire as a single cubic Bezier (`GraphicsPath.AddBezier`) stroked with a wide pen, which GDI+ flattens into line segments first. Wine's `flatten_bezier` judged flatness only by the distance of the curve's middle point from the chord. For a point-symmetric S-curve, which is what Grasshopper's wires are, that middle point lies on the chord, so the whole curve was drawn as one straight line. Upstream Wine (11.18, 11.19 and master) behaves the same way.
- **Solution**: when the two control points lie on opposite sides of the chord, the segment is only accepted once both control points are also within tolerance, so S-curves are subdivided until each half is C-shaped. C-shaped curves (arcs, ellipses, rounded rectangles) flatten exactly as before. The control points are measured relative to the segment's start, like the middle point: with absolute coordinates, rounding made the check miss shallow S-curves about 100,000 units from the origin.

### Patch 09: HTML Dialogs for RhinoScript's HtmlBox
- **Subsystem**: `dlls/mshtml/htmldlg.c` (new), `dlls/mshtml/htmlwindow.c`, `dlls/mshtml/oleobj.c`, `dlls/ieframe/events.c`
- **Problem**: `Rhino.HtmlBox` loads `mshtml.dll` and calls `ShowHTMLDialogEx`, which Wine doesn't export (`ShowHTMLDialog` was a stub returning `E_NOTIMPL`). RhinoScript then returns `Null` without showing anything. Installing Internet Explorer with winetricks doesn't help 64-bit Rhino.
- **Solution**: `ShowHTMLDialogEx` hosts Wine's WebBrowser control in a dialog frame sized from the options string (`dialogWidth`, `dialogHeight`, `dialogLeft`, `dialogTop`, `center`, `resizable`, `scroll`), modal or modeless. The dialog's top-level window exposes `dialogArguments` and `returnValue`, readable from inline scripts, and `window.close()` closes the dialog. `ShowHTMLDialog` forwards to it. ieframe's `IEnumConnections::Next` returned sinks without AddRef, so mshtml's `window.close()` path released every `DWebBrowserEvents2` sink once too often; it now AddRefs as COM requires.
- **Needs**: the 64-bit Wine Gecko in the prefix, which `deploy-rhino.sh` installs (wineboot only installs the 32-bit one).
- **Follows McNeel's `Rhino.HtmlBox` documentation**: a size without a unit is in em (as in IE 5 and later), `dialogHeight` is at least 100 px, and without `dialogWidth`/`dialogHeight` the dialog takes its size from the page's root element before it is shown. `window.dialogWidth`, `dialogHeight`, `dialogLeft` and `dialogTop` read and change the dialog's geometry, and `unadorned:yes` gives a dialog without a frame.

### Patch 10: Title Bar Height and Placement From the Window Manager's Frame
- **Subsystem**: `dlls/winex11.drv/event.c`, `x11drv.h`, `x11drv_main.c`
- **Problem**:
  - Wine placed the client area below its own 26 px caption while the window manager drew a 28 px title bar, so maximizing or restoring laid every window out twice.
  - Following the window manager's title bar changes Wine's caption height for the session, which changes the layout and, for small windows, the decorations of windows already shown. When a window's decorations change, Mutter and its forks (Cinnamon's Muffin, GNOME Shell) recreate its damage object outside of an X error trap, and if the window is being destroyed meanwhile the shell exits on `BadDrawable`. On Linux Mint, Cinnamon died while `install.sh` ran Wine, leaving the desktop without panel, window controls or keyboard input.
  - Wine places top-level windows from the window manager's synthetic `ConfigureNotify`. Mutter and Muffin send one only for a move without a resize; when maximizing they move the frame and resize the window at once, and Wine kept the window at its restored position: Rhino's menu bar and toolbars were hit-tested there and ignored the mouse, while the viewports (X windows of their own) still worked.
- **Solution**: Wine reads `_NET_FRAME_EXTENTS` and matches its caption height to the window manager's title bar, for unscaled (96 DPI) windows, as the extents are physical pixels. It reads the window manager's name (`_NET_SUPPORTING_WM_CHECK`, `_NET_WM_NAME`) once and keeps its own caption height under Mutter, Muffin and GNOME Shell. The `GravityNotify` events Wine generates for the children of a moved frame also place managed top-level windows, from the X window's last known size.
- **History**: until 1.5.9: 24, 27, 43 and 44.

### Patch 11: One Taskbar Entry per Rhino Version
- **Subsystem**: `dlls/winex11.drv/window.c`
- **Problem**: Wine names every window's X11 class after the program, and Rhino 7, 8 and 9 are all `Rhino.exe`. Taskbars match windows to menu entries by that class, so Cinnamon and KDE grouped the three versions under one button and one icon.
- **Solution**: when `WINE_WM_CLASS` is set, Wine uses it as the window class. `rhino-linux` sets `rhino7`, `rhino8` or `rhino9`, and each version's menu entry has the matching `StartupWMClass` and the icon of its own `Rhino.exe`. Without the variable nothing changes.

### Patch 12: Rotating and Panning When Pointer Warps Are Refused
- **Subsystem**: `dlls/winex11.drv/mouse.c`
- **Problem**: Rhino warps the cursor to the other side of a viewport when it leaves it while rotating or panning. Xwayland refuses such warps, so every following event looked like a jump across the viewport and the view spun.
- **Solution**: when the first position after a warp during a drag shows it was refused, positions are reported moved by what the warp would have moved them, until the buttons are released, as `SetCursorPos` always moves the cursor on Windows. With `WINE_DISABLE_CLIP_CURSOR=1`, which `rhino-linux` sets, `ClipCursor` doesn't confine the pointer.

### Patch 13: One wineserver per PID Namespace
- **Subsystem**: `server/request.c`, `dlls/ntdll/unix/server.c`
- **Problem**: the wineserver signals and suspends its processes by their Unix ids. A process in a sibling PID namespace, like one in another Flatpak instance of the app, reports ids that mean nothing or another process there: Wine processes outlived their server and threads could be suspended by mistake.
- **Solution**: the server refuses such connections, the client stops with an explanation, and `wineserver -k` says why it can't signal a server it can't see.

### Patch 14: Antialiasing in OpenGL Viewports
- **Subsystem**: `dlls/winex11.drv/opengl.c`, `dlls/win32u/opengl.c`, `dlls/opengl32` (`unix_wgl.c`, `unix_thunks.c`, `unix_thunks.h`, `make_opengl`)
- **Author of the framebuffer queries**: [Gavin Metzler](https://github.com/gavinmetzler)
- **Problem**: with EGL, Wine 11's default OpenGL backend on X11, NVIDIA only offers configs with an alpha channel on a 32-bit visual, and Wine doesn't let windows of another depth than the screen's draw with OpenGL, so no window format had alpha. Rhino's OpenGL pipeline looks for one to list its antialiasing modes: the list stayed empty, and after showing a layout with a detail, Rhino turned multisampling off for good, leaving every viewport jagged until a restart. Other applications (SDL, OpenTK) found no format at all.
- **Solution**: windows of these formats are created with a config of the screen depth and the same color sizes, and Wine renders into a framebuffer object of the requested format (alpha, samples, depth, stencil), which it copies to the window. Attachment queries on the default framebuffer (`glGetFramebufferAttachmentParameteriv` with `GL_BACK_LEFT`, `GL_DEPTH`, ...) are answered from that framebuffer object, and `GL_FRAMEBUFFER_ATTACHMENT_OBJECT_TYPE` reports `GL_FRAMEBUFFER_DEFAULT`; before, they described the host surface without alpha, and Rhino went jagged again after a layout on NVIDIA's driver. Windows drawn straight to their host surface (AMD, Intel, Zink) are queried as before.
- **History**: until 1.5.9: 34 and 41.

### Patch 15: Faster Rhino Start
- **Subsystem**: `dlls/dwrite/font.c`, `dlls/ws2_32/socket.c`, `dlls/kernelbase/debug.c`, `dlls/combase/rpc.c`, `dlls/ntdll/env.c`
- **Problem and solution**, measured as time until Rhino 8 is ready:
  - **Font files** (12.6 s to 9.9 s): DirectWrite's loader dropped a file's mapping as soon as its last stream was released, and building the system font collection asks for the same file many times in a row: Rhino 8's UI thread opened each of 871 font files about fifty times (43,000 opens, each several wineserver requests). The loader now holds the 32 streams it handed out last: 4,180 opens. The collection is unchanged (324 families, 2,064 faces).
  - **Cloud metadata check** (9.9 s to 6.8 s): Rhino 8 asks `169.254.169.254` whether it runs on AWS EC2, synchronously on its UI thread; off a cloud machine the connection waits for Rhino's 3 s timeout. With `WINE_LINKLOCAL_UNREACHABLE=1`, `connect()` and `ConnectEx()` fail link-local IPv4 destinations (IPv4-mapped too) at once with `WSAEHOSTUNREACH`. `rhino-linux` sets it unless the firmware names a cloud provider.
  - **Module lookups** (6.8 s to 6.4 s): `EnumProcessModules`, `GetModuleBaseName`, `GetModuleFileNameEx` and `GetModuleInformation` through a real handle to the own process (as .NET's `System.Diagnostics.Process` uses) read the loader list in place instead of one wineserver round trip per entry: wineserver requests during startup 179,000 to 91,000.
  - **COM local servers**: waiting for an out-of-process server to register (BITS, which Rhino 8 activates) spun a CPU core for a second at a time; it now waits on its process, or polls after 10 ms doubling up to a second. BITS is ready in 60 ms, and Rhino exits a second sooner.
  - **Environment lookups**: the end of each string is found four characters at a time; .NET's JIT makes two lookups per compiled method (28,000 while Rhino 8 starts).
- **History**: until 1.5.9: 36, 37, 38, 39 and 40.

### Patch 16: Background Windows Don't Take the Focus
- **Subsystem**: `dlls/winex11.drv/window.c`
- **Author**: [Gavin Metzler](https://github.com/gavinmetzler)
- **Problem**: while a script ran with Rhino minimized or behind another application, Rhino came back up and took the focus every time the script updated the screen. Wine follows the window manager's `_NET_ACTIVE_WINDOW`, but when no X11 window is active (a Wayland window has the focus under Xwayland), it kept the last Wine window foreground, and each activation of one of its windows asked the window manager to activate it, which restored and focused it.
- **Solution**: with no X11 window active, the desktop window becomes the foreground window, so Wine's foreground rules apply to the application again, and a window Wine keeps minimized isn't activated on the X11 side.

### Patch 17: Vulkan Acquires Don't Wait For Ever
- **Subsystem**: `dlls/win32u/vulkan.c`
- **Problem**: DXVK asks for the next swapchain image with no time limit. Rhino froze once with black windows: its UI thread waited for WPF's render thread, which waited for DXVK's present thread, blocked in `vkAcquireNextImageKHR` (NVIDIA, Xwayland, no GPU fault). Not reproduced since.
- **Solution**: an acquire with an infinite timeout waits in 1 s slices; after 10 s without an image it returns `VK_ERROR_OUT_OF_DATE_KHR`, which Vulkan applications handle by recreating the swapchain. Checked with an acquire that can never be satisfied: out of date after 10 s. In normal use it never fires.

### Patch 18: GL and Vulkan Surfaces Follow Resizes
- **Subsystem**: `dlls/winex11.drv/init.c`, `dlls/winex11.drv/opengl.c`, `dlls/win32u/opengl.c`, `dlls/win32u/window.c`
- **Authors**: [krolaper](https://github.com/krolaper) (X server sync, EGL surfaces), [embedk](https://github.com/embedk) (repaint after resize), from [issue #3](https://github.com/Jabern/rhino-linux/issues/3)
- **Problem**:
  - Rhino 5 renders its raster print preview and output ("Image File" destination) through a hidden 50x50 window: it resizes it to the bitmap size, draws, and reads the pixels back without ever swapping. The resize stayed queued on Wine's X connection, so Mesa's GLX driver kept drawing at 50x50; Mesa's EGL driver only follows a window's size on `eglSwapBuffers`; and Wine's framebuffer surfaces (patch 14, and NVIDIA's EGL) wait for a present before following a resize. The page was black except a 50x50 px tile.
  - Maximizing a viewport (double-click on its title) left the newly shown part black until Rhino drew again for some other reason: the host drawable of a GL or Vulkan surface usually follows a new size only once a frame was presented, so the frame Rhino draws for the resize still has the old size (AMD RX 9070 with Mesa, NVIDIA RTX 3070).
- **Solution**: `XSync` after `XConfigureWindow` when a client window changes size; a surface that never swapped gets a new `EGLSurface` at its new size, made current again with its swap interval; a framebuffer surface that never presented resizes as soon as the new size is seen; and a window whose surface changed size is invalidated once after its first present at the new size. Windows that presented already keep their frame while they are resized.
- **Checked**: Mesa llvmpipe EGL, 2,500 of 31,684 pixels valid without the EGL part, all with it; a Win32 program doing Rhino 5's sequence on NVIDIA EGL and GLX and llvmpipe, with and without alpha formats; Rhino 8 `ViewCaptureToFile` at 2400x1600; maximized Perspective in Rhino 8 on NVIDIA whole 250 ms after the double-click, three quarters black for over a second without the patch.
- **History**: until 1.5.9: 46, 47, 48 and 50.

### Patch 19: WPF Gets Its Windows 10/11 Styles in Dark Mode
- **Subsystem**: `dlls/uxtheme/system.c`
- **Problem**: Wine has no dark visual style, so Rhino's dark mode turns the theme off and uses classic controls with dark system colors (`tools/windows-colors-dark.reg`). WPF then loads its classic styles. Eto draws Rhino's WPF number fields with the Xceed toolkit, which only ships Aero2 styles: it fell back to its generic style, whose background is a fixed white, under Rhino's light text (Rhino Render options, Rendering panel).
- **Solution**: a Wine setting, `ReportTheme` in `HKCU\Software\Wine\AppDefaults\<app.exe>\Uxtheme` (or `HKCU\Software\Wine\Uxtheme`). With it and the theme off, `IsThemeActive` returns TRUE and `GetCurrentThemeName` returns Windows' names for Aero (`aero.msstyles`, `NormalColor`, `NormalSize`), which WPF needs to pick Aero2. `IsAppThemed` and `OpenThemeData` keep following the real theme, so WinForms and the common controls stay classic and dark. The colors files set it for Rhino.exe only.

### Patch 20: Command History Scrolls by Its Rows
- **Subsystem**: `dlls/riched20/editor.c`
- **Author**: [embedk](https://github.com/embedk) ([issue #3](https://github.com/Jabern/rhino-linux/issues/3))
- **Problem**: the newest line of Rhino's command history was cut off. Rhino appends its text, then sends `WM_VSCROLL` `SB_BOTTOM` and `SB_LINEUP` to hide the trailing empty line. Wine scrolled one line by the default style's height, which falls back to 24 px when that style was never measured: with 15 px rows that is more than a row.
- **Solution**: `SB_LINEUP` and `SB_LINEDOWN` scroll by the row at the top of the view, as native rich edit does, and the default line height falls back to the first row's height before 24 px. Wine's riched20 `editor` tests give the same results with and without it.

### Patch 21: Monitor Offsets and Work Areas, Primary Monitor and DPI
- **Subsystem**: `dlls/win32u/window.c`, `dlls/winex11.drv/xrandr.c`, `dlls/winex11.drv/display.c`
- **Problem**:
  - `get_maximized_rect` and `get_min_max_info` applied a monitor's offset to child windows too, whose coordinates are relative to their parent: a maximized MDI child on a secondary monitor moved off its parent.
  - `SetWindowPlacement` moved the positions it is given into the monitor's work area, also for child windows. Rhino's viewports are MDI children, and a maximized one sits at -2,-2 in its parent; when the main window was restored or maximized, Rhino set that viewport's placement again, and Wine moved it to the work area's top left corner, 0,30 under a 30-pixel top panel. A strip of the Top viewport behind it and a black bar showed above it, and stayed when the window was then minimized and restored (Rhino 9 on KDE Wayland).
  - Under Xwayland bridges that change the XRandR primary output with the focus (`xwayland-satellite` under Niri), Wine's virtual screen origin moved with it, and windows and pointer coordinates were off by a monitor's width.
  - Rhino on Linux's Interface size sets Wine's `LogPixels`, which each process reads when it starts as its system DPI. The X11 driver also gave each monitor the system DPI of the process that set up the session's display cache, which then stayed for the whole session, and Rhino's per-monitor aware windows use the monitor's DPI: after a change Rhino often came up at the old size, or with menus, toolbars and panels at different sizes and black areas ([issue #4](https://github.com/Jabern/rhino-linux/issues/4)).
- **Solution**: child windows are left out of the monitor adjustments, also out of `SetWindowPlacement`'s check that a window is on screen; the monitor at the root origin (0, 0) is the primary one when there is one; and the X11 driver reports its monitors without a DPI, which win32u reads as the process's system DPI, so each process sees the DPI it started with, as on Windows after a scale change. Checked in Rhino 8: a start at 100 % right after 200 %, and a second Rhino at 200 % next to one at 100 %, are laid out at their own size.
- **Checked**: Rhino 9 with Perspective maximized, on KDE Wayland with NVIDIA: after restoring, maximizing and unminimizing the window, only Perspective shows, where Rhino's `SetWindowPlacement` call with -2,-2 had moved it to 0,30; the four-viewport layout and Rhino 8 are unchanged.
- **History**: until 1.5.9: 19, 20 and 52. The `SetWindowPlacement` part is new in 1.5.11. The multi-monitor parts weren't checked again in 1.5.11 (one monitor here).

### Patch 22: Material Previews in the Libraries Panel
- **Subsystem**: `include/shobjidl.idl`, `dlls/shell32/shfldr_fs.c`, `dlls/combase/usrmarshal.c`
- **Author**: [embedk](https://github.com/embedk) ([PR #7](https://github.com/Jabern/rhino-linux/pull/7))
- **Problem**: Rhino's Libraries panel showed generic file icons instead of material previews. Rhino gets them from its own shell thumbnail handler through `IShellFolder::GetUIObjectOf(IID_IExtractImage)`, from worker threads while the handler is apartment-threaded, so COM must marshal `IExtractImage`: Wine had no definition of it, so no proxy. Wine only looked for a handler under the extension (`HKCR\.rmtl\ShellEx\{IID}`), while Rhino registers it under the ProgID. And on 64-bit, `HBITMAP_UserMarshal` writes an in-process handle as 4 bytes while `HBITMAP_UserUnmarshal` read 8.
- **Solution**: `IExtractImage` and `IExtractImage2` are defined in `shobjidl.idl`, so actxprxy generates their proxy and stub; shell32 also looks under the extension's ProgID; combase reads the 4 bytes it wrote. `deploy-rhino.sh` registers actxprxy again for existing prefixes. Checked in Rhino 9: the Render Content library shows rendered spheres.

### Patch 23: Typing With a Locale Windows Has No LCID For
- **Subsystem**: `dlls/win32u/input.c`, `dlls/user32/input.c`
- **Problem**: with `LANG` (or `LC_MESSAGES`, `LC_ALL`) set to a locale such as `en_DK` or `en_SE`, Rhino 9 ended as soon as one typed in its command line, and its Help panel the same way (found by embedk, [PR #8](https://github.com/Jabern/rhino-linux/pull/8)). Windows knows these locales only as custom ones, with the LCID `LOCALE_CUSTOM_UNSPECIFIED` (0x1000), and Wine built the keyboard layout from the user locale: `0x10001000`. .NET's `InputLanguage` makes a culture of the layout's language, `CultureInfo(0x1000)`, which throws.
- **Solution**: keyboard layouts get US English when the user locale has no LCID of its own (its primary language is neutral), in win32u and in user32's copy, and activating that layout is accepted. Rhino's language and formats still follow the locale. Checked in Rhino 9: typing works with `en_DK` and `en_SE`, and `de_DE` and `en_US` are unchanged.

### Patch 24: Technical Display Mode in Rhino 7
- **Subsystem**: `dlls/ntdll/heap.c`, `dlls/user32/input.c`, `dlls/win32u/winstation.c`, `include/ntuser.h`
- **Problem**: Rhino 7 took 6 minutes (360 s) to draw the first frame of a scene of spheres in Technical display mode. Two parts of Wine were slow under it:
  - **Heap**: a free list holds blocks of a range of sizes, and the heap walked a request's whole list for a block large enough. Rhino grows buffers step by step, so the list filled with freed blocks just too small, and each allocation took longer than the last.
  - **`GetKeyState`**: Rhino 7 checks keys (Esc) in tight loops, on its main thread and its workers. In Wine each call was a system call into win32u, about 80 ns.
- **Solution**: after 16 blocks too small, the heap takes a block of the next list, whose blocks are all large enough. win32u tells user32 which shared objects it found for the thread's input and desktop (in the thread's `ntuser_thread_info`), and user32's `GetKeyState` reads the key state there as win32u would, under the objects' seqlock. It still makes the system call when the thread's key state may be behind the desktop's or the object changed (another thread input after `AttachThreadInput`). 64-bit only.
- **Checked**: Rhino 7's first Technical frame took 136 s with the heap change and 54 s with both (a mesh: 4.3 s, then 3.0 s); what remains is mostly Rhino's own code. Frame rates are unchanged: the GPU is the limit. `GetKeyState` takes 3 ns instead of 80 ns, and it returned what `NtUserGetKeyState` returned in 53 million checks, from threads with and without a window, while keys were pressed. In Rhino 8 the first Technical frame went from 12.2 s to 11.6 s.

### Patch 25: Releasing Shared Locks Nobody Waits For
- **Subsystem**: `dlls/ntdll/sync.c`
- **Problem**: the last reader to release an SRW lock always called `RtlWakeAddressSingle`, even when nobody waited. Technical display mode in Rhino 7 and 8 takes such locks from many threads at once, and those calls contend for a spin lock of their own: about 7% of the main thread's time.
- **Solution**: only exclusive waiters wait for the readers to go, and each counts itself in `exclusive_waiters` before it looks at them, so the release wakes only when one is counted. Checked in Technical display mode: `RtlWakeAddressSingle` and its spin lock are gone from the profile in Rhino 7 and 8, and Rhino 7's CPU use at 16 FPS went from 57% to 52%.

### Patch 26: Faster `qsort` Swaps
- **Subsystem**: `dlls/msvcrt/misc.c` (msvcrt, ucrtbase and the other C runtimes built from it)
- **Problem**: Wine's `qsort` and `qsort_s` follow Microsoft's algorithm on purpose, so that equal elements end up in the same order as on Windows, and they swapped elements one byte at a time. Rhino 8 sorts a lot while it draws its first Technical frame: 13% of its main thread was in Wine's sort code, not counting Rhino's own comparisons.
- **Solution**: elements whose address and size are multiples of 8 (or 4) bytes are swapped 8 (or 4) bytes at a time; others still byte by byte. The comparisons, and so the order, are unchanged. Checked: Wine's msvcrt `misc` tests pass. Sorting 200,000 elements made the same comparisons and gave the same order, and took 18% less time with 24-byte elements and 44% less with 64-byte ones. In Rhino 8 the sort code's share went from 13.1% to 10.6% of the main thread, and the first Technical frame from 11.6 s to 11.3 s.

### Patch 27: Dialogs Drawn Whole When They Open
- **Subsystem**: `dlls/win32u/dce.c`, `dlls/win32u/window.c`, `dlls/win32u/win32u_private.h`
- **Reported by**: [aristocompasso](https://github.com/aristocompasso), [issue #12](https://github.com/Jabern/rhino-linux/issues/12)
- **Problem**: Rhino 9's dialogs (Select Color) sometimes came up partly white: only the color list and the color wheel were drawn, without the background, the sliders' row, the swatches or the OK and Cancel buttons, until the pointer went over them. A new window starts with a window surface, filled with white. Once WPF's swap chain gives it a Vulkan client window, the next `SetWindowPos` makes it draw directly, and Wine copied the old surface into the window. That copy holds only what went through GDI (DXVK's partial presents: the list and the wheel), and it went over the Vulkan frame WPF had already presented, since X11 DCs draw over child windows. When WPF's first frame came before that `SetWindowPos`, the dialog stayed white where nothing changed.
- **Solution**: the copy leaves out what the window's GL and Vulkan surfaces show on screen themselves (their client windows aren't offscreen); the old surface never held those frames.
- **Checked**: Rhino 9 in dark mode under Mutter (headless, Xwayland), Select Color opened and closed 30 times with the same native build: 10 partly white without the patch, none with it. Options and the Layer Material dialog: 10 times each, all drawn.

### Patch 28: Deleting Shader and Program Names 0 and ~0
- **Subsystem**: `dlls/opengl32/make_opengl`, `dlls/opengl32/thunks.c`, `dlls/opengl32/tests/opengl.c`
- **Reported by**: [krolaper](https://github.com/krolaper), [issue #11](https://github.com/Jabern/rhino-linux/issues/11), who also proposed the fix
- **Problem**: OpenGL requires `glDeleteShader(0)` and `glDeleteProgram(0)` to do nothing, but Wine's object lookup turned zero into the name it uses for unknown objects, and the driver recorded `GL_INVALID_VALUE`. Some applications also keep `~0` (all bits set) as "no shader" and delete it unconditionally; Mesa and NVIDIA record `GL_INVALID_VALUE` for it. The error stays set until `glGetError()`, so an application that checks for errors after attaching its shaders took it as a failed build: its program was never linked and drew nothing.
- **Solution**: `glDeleteShader` and `glDeleteProgram` return at once for the names 0 and ~0, which can never name an object. Other unknown names still reach the driver. The generator `make_opengl` makes the same change, so it survives regenerating the thunks. The test checks that neither name leaves an error.
- **Checked**: on NVIDIA and Mesa llvmpipe, in 64-bit Wine and WoW64: 0 and ~0 leave no error, an unknown name (12345) still gives `GL_INVALID_VALUE`, and real shaders and programs are deleted.

### Patch 29: Count 32-bit Static OpenMP Loops Without Overflow
- **Subsystem**: `dlls/vcomp/main.c`, `dlls/vcomp/tests/vcomp.c`
- **Problem**: when a static OpenMP loop's bounds are more than INT_MAX apart, `last - first` overflows `int`. GCC 16 assumes it doesn't and, in 32-bit builds, sign-extends the count: a loop from 0 down to INT_MIN gave each of two threads 637,261,408 chunks instead of about 8.7 million. Wine's test helper has the same overflow and GCC compiles it the same way, so the tests passed with the wrong count.
- **Solution**: compute the difference and the division as unsigned, in `vcomp` and in the test helper; the step is always positive there. An earlier version of this patch fixed only `vcomp` and kept the signed division, so the unchanged test failed 108 times in 32-bit.
- **Checked**: Wine's `vcomp` tests pass in 64-bit and 32-bit, and the fixed test fails 108 times against the old code. The same change is ready for upstream Wine.

### Patch 30: Rhino 9's Autocomplete List Stays Under the Command Line
- **Subsystem**: `dlls/winex11.drv/window.c`, `dlls/winex11.drv/x11drv.h`
- **Reported by**: [Vk-2208](https://github.com/Vk-2208), [issue #14](https://github.com/Jabern/rhino-linux/issues/14)
- **Problem**: Rhino 9's command-line autocomplete is a WPF window. WPF creates its windows with a caption and removes it before showing them. Wine decides at creation whether the window manager handles a window, from the styles it has then, and never takes that back. So the list was a normal managed window owned by Rhino's main window: on Niri (through xwayland-satellite) it opened as a separate floating window in the middle of the screen and took the focus.
- **Solution**: a window that has never been mapped is checked again when it is first shown; without a caption, a thick frame or activation it goes to the X server unmanaged, as popups do. A window that is being hidden no longer becomes managed only because it was the active one; this happened after a click on the list.
- **Checked**: Rhino 9.1 under Niri 26.04 with xwayland-satellite 0.8.3 (nested) and under Mutter: the list opens under the command line both times, without a frame or focus border; Rhino keeps the focus; an item can be picked with the pointer or with the keyboard. The floating panels and dialogs stay managed.

### Patch 31: Rhino 9's Popup Toolbars and Tooltips Aren't Black
- **Subsystem**: `dlls/win32u/window.c`
- **Problem**: Rhino 9's popup toolbars (middle click) and tooltips are WPF windows with per-pixel alpha. WPF gives them a Direct3D device, so DXVK makes a Vulkan surface on each, but draws them with `UpdateLayeredWindow`. A window with a GL or Vulkan surface has its client area clipped out of its window surface, where the client window is meant to show; patch 07 renders the client windows of layered windows offscreen, so for these windows nothing was left. Up to Wine 11 an empty clip meant no clip; Wine 12.0-rc1 clips everything (upstream commit c9afae15), so the colors never reached the X window: the popups and tooltips were solid black.
- **Solution**: windows drawn with `UpdateLayeredWindow` keep their whole surface; their client surfaces aren't clipped out of it. Layered windows that use `SetLayeredWindowAttributes` and other windows are clipped as before.
- **Checked**: a test program with a D3D9Ex device on a layered window (`GetDC` on the back buffer, then `UpdateLayeredWindow`) was black on 12.0-rc1 and shows its colors and alpha with the patch, as on 11.20. Rhino 9.1 under Mutter: the middle-click popup, its cascading toolbar and the tooltips are drawn. Rhino 8's popup, not a layered window, is unchanged.

### Patch 32: Plug-ins With Cloud Zoo Licenses Get Their License
- **Subsystem**: `dlls/crypt32/object.c`, `dlls/crypt32/tests/object.c`
- **Problem**: VisualARQ 3 in Cloud mode stayed unlicensed, with no message, while Rhino's own Cloud Zoo license worked (issue #15). Before Rhino asks Cloud Zoo for a plug-in's license, `ZooClient.ClientManager.GetLicense` checks that the plug-in is signed by a certificate from McNeel (`IsCallerSignedByMcNeel`). That check loads McNeel's two root certificates from ZooClient.dll's resources: it reads each PEM file as text and passes it to `X509Certificate2` as UTF-16 bytes (`Encoding.Unicode.GetBytes`). Windows' `CryptQueryObject` decodes base64 written as UTF-16; Wine's did that for signed messages, not for certificates, so it returned `CRYPT_E_NO_MATCH`, the exception ended `GetLicense`, and no license was asked for. Wine's test said Windows refuses UTF-16 certificates, but its UTF-16 sample had a comma in place of an `M`, so Windows refused it as invalid base64.
- **Solution**: certificates, CRLs and CTLs given as base64 are also tried as UTF-16, as signed messages already were. The test's UTF-16 sample is corrected, and it is expected to load, but not as binary.
- **Checked**: Wine's crypt32 object test passes (17 tests). Both McNeel root certificates load as UTF-16 PEM. Rhino 8.36 with VisualARQ 3.13.1 in Cloud mode: before, VisualARQ said it was "running in unlicensed mode" and nothing was asked of Cloud Zoo; with the patch, Rhino shows "VisualARQ Needs a License", and logging in asks Cloud Zoo, which answers that the account has no VisualARQ license (the test account has none).

### Patch 33: Rhino 9 Opens Models From the Prefix's drive_c Given on the Command Line
- **Subsystem**: `dlls/ntdll/unix/file.c`
- **Problem**: Rhino 9.1 crashed at start whenever the launcher passed it a model stored in the prefix's `drive_c` (from a file manager or `rhino-linux <path>`), with or without images. Wine leaves the prefix folder, `/dev`, `/proc` and `/sys` out of directory listings so that searches through `Z:` don't walk into them, but it also hid them from a lookup of their exact name: `FindFirstFileW("Z:\home\…\<prefix>")` failed although the folder exists. The shell parses a path one folder at a time with `FindFirstFileW`, so `SHCreateItemFromParsingName` returned "file not found" for any `Z:` path through the prefix. After opening a model, Rhino adds it to its recent files; MFC's `CRecentFileList::Add` asks the shell for the file and throws when it fails, and at start nothing caught it. Through File > Open, MFC showed "Encountered an improper argument." instead.
- **Solution**: the hidden folders are left out only of listings with a wildcard (or without a mask); a lookup of the exact name finds them, as on Windows. The launcher also passes a model inside `drive_c` by its `C:` path.
- **Checked**: `SHCreateItemFromParsingName` on a `Z:` path into the prefix returns "file not found" (0x80070002) on Wine 11.20 and 12.0-rc1, and succeeds with the patch. `dir Z:\` still leaves out `dev`, `proc` and `sys`, and a listing of the folder holding the prefix still leaves out the prefix. Wine's ntdll `directory` and kernel32 `file` tests pass as before (0 failures). Rhino 9.1 opens a model from `drive_c` given as a Linux path, with the patch or with the launcher change alone; without them it crashed every time.


### Patch 34: WebView2-Linux Draws Inside Rhino's Windows
- **Subsystem**: `dlls/winex11.drv/window.c`, `event.c`, `bitblt.c`
- **Problem**: [WebView2-Linux](https://github.com/Jabern/WebView2-Linux) answers Rhino 8 and 9's WebView2 calls with a Linux Chromium (CEF) instead of Microsoft's Edge runtime. Chromium draws into an X window, but Wine gives a child window no X window of its own, so the browser had nowhere inside Rhino's window to draw.
- **Solution**: a child window with the `__wine_x11_native_child` property gets its own X window for the browser to draw into. It follows the Win32 visibility of the window and of its parents, including a parent without an X window being shown or hidden, and it is cut away for input where it is hidden or clipped. The Win32 focus stays with the window when the X focus moves into the browser. This is WebView2-Linux's `wine-patches/0002`, rebased onto patch 30: only its `WindowPosChanged` hunk moved. When a window is minimized or restored, the X windows below it are placed and clipped again: minimizing clips them away, and the driver, which keeps the rects from before, saw no change on restore and left them so, black and without clicks. A window manager slow to show a floated window does the same (WebView2-Linux has this in its `0001` as of v0.1.10; here it is part of this patch, on patch 07's code).
- **Checked**: `tests/webview2` in Rhino 8.36 and Rhino 9.1 with WebView2-Linux v0.1.0. Pages load, scripts and web messages work, and the Script Editor, Command Help and Web Browser panels draw inside Rhino as they do with Edge. Edge WebView2 still works with the patch. The minimize and restore part: the test of WebView2-Linux v0.1.10 fails without it and passes with it; in Rhino 9 the page came back in 15 of 15 restores both without and with it, so Rhino has not shown that bug here. One difference from Edge, in WebView2-Linux itself: a `file:///C:/` page sees a Linux path as its own address.

### Patch 35: WPF Renders on the GPU When It Has More Than 4 GiB
- **Subsystem**: `dlls/win32u/sysparams.c`
- **Problem**: Wine writes each GPU's memory to the registry twice: `HardwareInformation.qwMemorySize` (64-bit) and `HardwareInformation.MemorySize` (32-bit, capped at 4 GiB - 1 on Windows). The cap used `ULONG_MAX`, which is 64-bit in Wine's Unix code, so nothing was capped and the cast to 32 bits kept the size modulo 4 GiB: an 8 GiB GPU got 0. WPF reads that value and, seeing no video memory, reports rendering tier 0 and draws in software. Rhino 8 and 9 use WPF for panels, dialogs and the command line. Upstream Wine has the same bug.
- **Solution**: cap at `0xffffffff`, as Windows does. From Revit on Linux (its patch 54).
- **Checked**: Rhino 8.36 and 9.1 with an 8 GiB RTX 3070: `MemorySize` was 0 and `RenderCapability.Tier` 0 (software) with patches 02-34; with the patch, `MemorySize` is 4294967295 and the tier is 2 (hardware), in both.

### Patch 36: `GetProcAddress` Doesn't Wait for the Loader Lock
- **Subsystem**: `dlls/ntdll/loader.c`
- **Problem**: Wine's `LdrGetProcedureAddress` always took the loader lock; Windows' `GetProcAddress` doesn't. A thread holding a lock of its own and calling `GetProcAddress` deadlocked with a thread that held the loader lock (in its thread-detach notifications) and waited for that same lock. Revit on Linux hit it when a model opened: native `msftedit.dll` held its feature-staging lock and asked ntdll for an export while an exiting thread ran `msftedit`'s `DLL_THREAD_DETACH`. Any program with native DLLs that do the same can hang this way, Rhino and its plug-ins included.
- **Solution**: when another thread holds the loader lock, a plain export of a loaded module is looked up without it, under a new SRW lock that guards the module tree (taken exclusively where modules are added and removed). Forwarded exports, modules not in the tree, modules that are not attached yet (still loading, with imports not fixed up and `DllMain` not run, or failing to load) and relay or snoop tracing still wait for the loader lock, as before. From Revit on Linux (its patch 47); v2 adds the attached check, which the first version lacked: it could hand out a DLL another thread was still loading.
- **Checked**: see patch 37: both were tested together.

### Patch 37: Exiting Threads Don't Wait Forever for the Loader Lock
- **Subsystem**: `dlls/ntdll/loader.c`
- **Problem**: a thread's exit takes the loader lock to send `DLL_THREAD_DETACH`. When another thread held it while running its own thread-detach notifications and those waited for the exiting thread (a DLL releasing a device whose worker threads it joins: DXVK's D3D11 device released from `TextEngine.dll` in Revit), neither could go on, and the process stayed alive after its last window closed. Lookups that Windows answers without the loader lock waited for it too: `GetModuleHandle` of a loaded DLL, forwarded exports, `RtlPcToFileHeader` (C++ exceptions and stack walks) and a `FreeLibrary` that isn't the last reference.
- **Solution**: an exiting thread waits up to a second while the loader lock's owner is in thread-detach notifications, then exits without its own notifications. `GetModuleHandle` (by base name, without a path, when one module has that name), forwarded exports whose target is loaded, `RtlPcToFileHeader`, releasing a reference that isn't the last one and unloading a resource-only DLL don't wait for the loader lock; they use the module tree lock of patch 36, which now also guards the module hash table. As in patch 36, a module that is not attached yet takes the locked path, and a forwarded export is resolved this way only when its target is pinned (the locked path adds a dependency that keeps an unpinned target loaded). `GetModuleHandle` takes the locked path while the calling thread has an activation context active, since that may redirect the name. A thread that exits without the loader lock leaves its TLS block allocated instead of freeing it, since a DLL being loaded may be growing that block, and `alloc_tls_slot` reads each thread's TLS pointer once, so one that such a thread clears meanwhile is never written through. From Revit on Linux (its patch 53), on top of patch 36; v2 adds the attached, pinned and activation-context checks and the TLS change. v3: each thread found holding the loader lock in thread-detach notifications gets its own second (one that took it over no longer finds the time used up); `alloc_tls_slot` gives a thread its grown TLS array only if the thread has not taken its array away meanwhile (compare-exchange; a module's block stored in an array its thread just gave up is leaked, as that array is); and a non-last `FreeLibrary` takes the lock-free path only for an attached module.
- **Limits**: a thread that gives up after a second sends no `DLL_THREAD_DETACH` and runs no TLS callbacks (only a `WARN` says so); on Windows the exit would wait. `GetModuleHandle` without the loader lock does not apply the executable's own manifest (the process default activation context): if it redirects a DLL name and only the unredirected copy is loaded, that copy is returned where the locked path would find none.
- **Checked**: v3 (the v1.5.42 runtime with `ntdll.dll` and `winex11.so` of 37 v3 and 38 v3 and WebView2-Linux v0.1.6): `tests/webview2` passes 16 of 16 in Rhino 8.36 and 9.1 with WebView2-Linux and with Edge (Edge with one known failure, patch 38), no crash log. As for v2, no run makes another thread wait on the loader lock, so the v3 changes (the per-owner second, polling, the compare-exchange, the attached check) are checked only by reading and by these runs not regressing. v2 (Wine 12.0-rc1 + 02-38 with 36/37 v2, in the v1.5.37 runtime with only `ntdll.dll` replaced): Rhino 8.36 and 9.1 start in 7.5 s and 11.2 s and close in 0.7 s and 3.5 s after the Exit command in `tests/perf` (1.1 s and 3.4 s with v1); `tests/webview2` passes 15 of 15 with WebView2-Linux and with Edge in both, no crash log. None of these runs makes another thread wait on the loader lock, so the lock-free paths and the 1 s exit timeout are not known to have run in them; Revit on Linux tests the deadlocks they fix. v1: patches 35-37 on 02-34, Rhino start, four viewports, `RhinoApp.Exit()` in about 1 s, `tests/webview2` 12 of 12.

### Patch 38: Web Panels Follow When Docked or Floated
- **Subsystem**: `dlls/winex11.drv/window.c`, `event.c`, `bitblt.c`, `init.c`, `x11drv.h`
- **Problem**: a child window with an X window of its own (patch 07; a WebView, patch 34) kept it in the X window of its old ancestor when it or a window above it got another parent, and lost it when that X window was destroyed: a web panel went blank when docked or floated. v1 fixed that, but in 1.5.38 the X window it moves sends Wine a `ReparentNotify`, and Wine took the new X parent, one of its own top-level windows, for a host window to watch: it selected only structure events on it, so that window (owned by the same thread, as in Rhino's panels) stopped getting keys and clicks after a web panel was docked into it or floated out. And with v2 a panel floated in a window of its own and docked back lost its page: docking frameworks (Revit's) move the panel to the dock with `SetParent` and destroy the floating window at once, while the X windows below the panel follow only in a queued update, so the floating window's X window took them, and the browser's, with it.
- **Solution**: the X window moves to the new nearest X parent, and waits in Wine's hidden parent while the old one is destroyed (v1). v2: `ReparentNotify` is ignored for a child's X window; a failed `XReparentWindow` is caught (after an `XSync`), logged and tried again at the next sync; the X parent is cleared when the X window goes and for a top-level window. v3: the X windows still in an X window that is destroyed (those of windows that left it, and other processes' child windows) are kept in the hidden parent too, and the queued update moves them on; a new window surface drops the shape the old one left. v4: with Edge a page docked back that way stayed black until its window was resized: Edge copies its frames into Rhino's top-level X window over its own X connection, unordered with Rhino moving that window's client window in or out of it, which can wipe the copy. When that client window goes offscreen or back (not when it only moves into a new X window of the same top-level, as after `SetParent` to the desktop), once the X server has done that move (`XSync`), the top-level window gets `WM_WINE_UPDATEWINDOWSTATE`, and the windows of other processes in it show their last frames again. And a child X window of another process that can't go to the hidden parent (`BadWindow`, `BadMatch`) no longer ends Rhino, and the others still go there when the list of child windows can't be had. From WebView2-Linux's wine-patches/0001 (v0.1.6: 47b8879, ccaa9e5, ca78ae0; v0.1.7: 6210e6f, 9dd0b09).
- **Checked**: v4 (the v3 runtime below with v4's `winex11.so` and WebView2-Linux v0.1.7): `tests/webview2` 16 of 16 in Rhino 8.36 and 9.1, with WebView2-Linux and with Edge, no crash log; Edge has no known failure left: its page shows at docked, floated, framed and re-docked in both (with v3 it was black after every re-dock, in about 13 Edge runs). Not checked: Rhino's own panels floated and docked back by hand, Revit with this patch, and the cost of the extra `XSync` while windows are dragged over a top-level window with a WebView in it. Two paths get no resync (read in the code, not run): a client window re-attached on the early-return path in `init.c`, after the top-level's X window is recreated; and a top-level whose visual changes (e.g. made layered or not), where `set_window_visual` recreates the X window and the parked children stay hidden until the window next moves, resizes or is shown. The shipped runtime v1.5.44 passes the same 16 of 16 in both Rhinos with both browsers. v3 (the v1.5.42 runtime with `ntdll.dll` and `winex11.so` of 37 v3 and 38 v3 and WebView2-Linux v0.1.6): `tests/webview2` 16 of 16 in Rhino 8.36 and 9.1 with WebView2-Linux; its "dock and float" test now also floats the form into a frame form, docks it back with `SetParent` and closes the frame at once, and checks the page's pixel: v2 fails it in Rhino 8 and 9 (page gone, grey), v3 passes. With Edge, 16 of 16 in Rhino 8.36 and 9.1 with the re-dock as a known failure (black, back after a 1 px resize). Not checked: Rhino's own panels floated and docked back by hand; 0001's re-dock fixes were checked in Revit by Revit on Linux, not here. v2 (Wine 12.0-rc1 + 02-38 with 36/37 v2, in the v1.5.37 runtime with `ntdll.dll` and `winex11.so` replaced): `tests/webview2` passes 16 of 16 in Rhino 8.36 and 9.1, with WebView2-Linux and with Edge, no crash log. Its "dock and float" test fails with the shipped 38 (v1) in Rhino 8 and 9: after docking, the window's X event mask is 0x420000 (no key or button events) and the key and click sent to it are lost; with v2 the mask stays 0x62c05f before, docked and floated. In Rhino 8 the key and click arrive at all three steps; Rhino 9 delivers no input to forms while its Script Editor runs the tests, so there only the masks were checked. Not checked: docking Rhino's own panels by hand, and Revit.

---

### Patch 39: WPF Draws 3D in Software Mode
- **Subsystem**: `dlls/rgb9rast` (new), `configure.ac`, `configure`
- **Reported by**: [miscasquel](https://github.com/miscasquel), [issue #16](https://github.com/Jabern/rhino-linux/issues/16)
- **Problem**: in software mode (`RHINO_WPF=software`, `DisableHWAcceleration=1`, and always in Rhino 7), WPF draws 2D on the CPU but 3D on a `D3DDEVTYPE_SW` Direct3D 9 device. For that it loads `RGB9Rast.dll` (`RGB9Rast_2.dll` before Vista), a Windows system DLL, and passes its `D3D9GetSWInfo` to `IDirect3D9::RegisterSoftwareDevice`. Wine has no such DLL. In Rhino 7 and 9, WPF's render thread then failed (0x88980406, `RhinoDotNetCrash.txt`) and windows with a `Viewport3D`, such as Octopus's solver, stayed white. In Rhino 8 the window usually hung Rhino when it opened: the UI thread waited in `CMilChannel::WaitForNextMessage` for a frame the idle render thread (`CPartitionManager::GetWork`) never reported.
- **Solution**: a builtin `rgb9rast.dll` that exports `D3D9GetSWInfo` (a stub that is never called). Wine's d3d9 and DXVK 2.4 return success from `RegisterSoftwareDevice` without calling it, and create the `D3DDEVTYPE_SW` device on their own renderer, so the 3D content is drawn on the GPU while the rest of WPF stays in software. Wine puts the DLL in a prefix's `system32` when it updates the prefix for a runtime build (a new `wine.inf`); it isn't found before that, so a copied runtime with the same `wine.inf` date as the prefix needs `wineboot -u`.
- **Checked**: `tests/wpf/run_wpf3d.py` (a `Viewport3D` window opened, maximized, restored, minimized and resized). Software mode without the patch: Rhino 7 and 9 white with a crash log, Rhino 8 hung (6 of 7 runs). With it, every step is drawn with no crash log: Rhino 9.1 in 6 of 6 runs (one with a MinGW-built stand-in), Rhino 8.36 in 3 of 3, Rhino 7 in 2 of 2; one more Rhino 7 run that waited 1.5 s instead of 4 s was still white right after opening, then drew. GPU mode still passes in Rhino 8 and 9. A WPF window without 3D was already drawn in software mode in Rhino 8 without the patch. Wine's builtin d3d9 in software mode and the 32-bit DLL were not run.

---

### Patch 40: RGBA Formats for Color Index Requests on Bitmaps
- **Subsystem**: `dlls/opengl32/wgl.c`, `tests/opengl.c`
- **Reported by**: [korbireischl](https://github.com/korbireischl), [issue #17](https://github.com/Jabern/rhino-linux/issues/17)
- **Problem**: layout details in VisualARQ's Hidden display mode were blank in vector prints and PDFs; raster ones were right. For a vector print VisualARQ (`Tibidabo21.dll`) draws the model with OpenGL on a DIB section and reads the depth buffer back to find the hidden lines. It asks `ChoosePixelFormat` for `PFD_DRAW_TO_BITMAP | PFD_SUPPORT_GDI | PFD_SUPPORT_OPENGL`, `PFD_TYPE_COLORINDEX`, 32 depth bits. Windows' GDI implementation has color index formats for bitmaps; Linux drivers only have RGBA ones, so Wine returned 0. VisualARQ carries on without a context, reads back no depth, and takes every line as hidden.
- **Solution**: when a memory DC gets a request for a color index format with `PFD_DRAW_TO_BITMAP` and there is none, `wglChoosePixelFormat` looks again for an RGBA one. Depth and stencil work the same with either. A program that draws in color index mode (`glIndex`) would get wrong colors instead of no context.
- **Checked**: Rhino 8.38 with VisualARQ 3.13.1 on an NVIDIA GPU, printed to PDF from a script. Without the patch all 14 vector PDFs are blank (two boxes in a perspective and a parallel detail, and the reporter's file); with it all 14 have their lines, the boxes' hidden lines are left out as in the raster PDF, and the reporter's file has 106 line segments, as in the PDF they made on Windows. The Wine test added with it fails without the patch and passes with it, and no other result of `opengl32_test` changes (NVIDIA). A small program with the same request reads the right depth back on NVIDIA, llvmpipe and Zink, and gets no format on any of them without the patch. The published runtime v1.5.48 prints the reporter's file and the parallel detail the same way. Not checked: Mesa's hardware drivers (AMD, Intel), Rhino's Print dialog, Rhino 7 and 9, the test on Windows, and a large VisualARQ project.

### Patch 41: Other Processes' Frames Show Again After a Restore
- **Subsystem**: `dlls/winex11.drv/event.c`, `init.c`, `dlls/win32u/window.c`, `include/wine/gdi_driver.h`
- **Problem**: with Microsoft's Edge WebView2 (`RHINO_WEBVIEW=edge`) the page in a floating window often stayed black after a program minimized and restored the window. Edge's processes copy their frames into the X window of Rhino's top-level window. `ShowWindow` has them copy their last ones as soon as the window is restored, but the window manager maps the X window only later (60-70 ms with mutter), and the X server then clears it. The `Expose` event goes to Rhino, which showed its own surfaces again but not Edge's, and a page that doesn't change draws no new frame. A window restored by the window manager, as from a task bar, is mapped first, and didn't lose its page. Also, a frame that came while the window was minimized was forgotten if it was the first one, or the first at a new size, and that page stayed black; and if it replaced an older one, the older one was shown after the restore.
- **Solution**: after the last `Expose` event of a series, the windows of other processes below the window are told to update, as when it moves, and show their last frames again. A frame that arrives while the top-level window is minimized counts when that window belongs to another process: the offscreen window isn't inside it then and keeps its contents, so the copy of the last frame kept for surfaces of the same process isn't used either.
- **Checked**: Rhino 8.38 and 9.3 under mutter, page colour read from the screen after each restore. With the v1.5.48 runtime a floating window's page in Edge stayed black after 10 of 12 (Rhino 8) and 3 of 12 (Rhino 9) restores by the program, and after 4 and 3 of 6 when the page had changed while minimized; with the patch after none. A trace shows each black page copied before the X window was mapped and never after. v1.5.28 and v1.5.37 have the bug too. Restored by the window manager, or docked in Rhino's main window, Edge's page came back each time without the patch as well (12 each). `tests/webview2`, whose "dock and float" test now minimizes and restores, passes 16 of 16 in both with Edge and with WebView2-Linux v0.1.10. Another bug, not this patch's: in Rhino 9 with WebView2-Linux a page docked in the main window stayed grey after 2 of 52 restores of that window with the patch and 15 of 180 without; WebView2-Linux v0.1.11 fixes it (0 of 130 in Rhino 9, 0 of 10 in Rhino 8). Not checked: other window managers, the cost of the extra updates, Revit, Rhino 7.

### Patch 42: List Views: Clicks for .NET, and the Header's Column Order
- **Subsystem**: `dlls/comctl32/listview.c`, `header.c` (also built as `comctl32_v6`)
- **Reported by**: ThomasAn, [McNeel forum](https://discourse.mcneel.com/t/rhino-on-linux/8820/1110)
- **Problem**: two faults in Rhino 7. In Options > Toolbars a click on a check box only selected the row: Rhino toggles it in WinForms' `MouseClick`, which `ListView` raises from `NM_CLICK`. WinForms doesn't pass `WM_LBUTTONUP` on to the control, and Wine sent `NM_CLICK` only from there. In the status bar's layer popup the layer's name was drawn over the colour, visibility and lock columns: Rhino sets the column order with `HDM_SETORDERARRAY` on the header itself, which sends no notification, and the list view went on using the column rectangles of the old order.
- **Fix**: `WM_LBUTTONDOWN` waits, as on Windows, until the button is released or the mouse is dragged. When released, the list view does what it did for `WM_LBUTTONUP`, `NM_CLICK` included, before `WM_LBUTTONDOWN` returns; when dragged, the messages are handled as before. The window procedure then doesn't get that `WM_LBUTTONUP`. The wait also ends when the button was released over another program's window. A `WM_LBUTTONDOWN` that a program sends while the button isn't pressed doesn't wait. The header sets a flag in the list view that owns it when its order is set.
- **Checked**: in Rhino 7.38, both on a hidden screen before and after. A test program with real mouse events (click, hold, fast click, empty area, double-click, drag, marquee, right-click; three styles of report view) gives the same notifications and selection as before, except that `NM_CLICK` comes inside `WM_LBUTTONDOWN`. Wine's listview, header and treeview tests pass, with a new one for the header's order that fails without the patch. The order of the click messages was not compared on Windows: it follows from WinForms' code.

### Patch 43: Tooltips With a Fill Color
- **Subsystem**: `dlls/uxtheme/property.c`
- **Reported by**: ThomasAn, [McNeel forum](https://discourse.mcneel.com/t/rhino-on-linux/8820/1112)
- **Problem**: Rhino 7's toolbar tooltips were black boxes with black text; only the mouse icons showed. A trace shows Rhino asking the theme for the "Tooltip" class's `TMT_GLOWCOLOR` (part 1, state 1), which Wine's theme doesn't define, and then filling the tooltip with RGB(0,0,0). Changing the tooltip colors in winecfg only changed the text.
- **Fix**: when the theme has no such color, `GetThemeColor` returns the system's tooltip background (`COLOR_INFOBK`), the color that belongs with the text color. Other classes and colors still fail as before.
- **Checked**: Rhino 7.38 on a hidden screen: black before, black text on white after. Not checked: which color Windows' own theme has there, dark colors, Rhino 8 and 9.

### Patch 44: Stopping Wine Doesn't Crash Its Server
- **Subsystem**: `server/process.c`
- **Problem**: `rhino-linux --stop` left an `explorer.exe` behind, which kept the Flatpak's sandbox alive. The launcher runs `wineboot -k`, which ends every process, also the `start.exe` that it was started by. `start.exe` keeps the program it starts in a job that ends with it, so the wineserver ended wineboot too, in the middle of its own request. The server then read the caller, which was gone, and crashed. A process whose threads wait in the kernel (ntsync) without a time limit doesn't notice that. The server saves the registry every 30 s and when it ends, so a crash also lost the changes since the last save.
- **Fix**: the `terminate_process` request checks that the caller still exists before it fills in the reply.
- **Checked**: the same wineserver without and with the patch, on a Rhino 7 copy, each stopped 8 times as the launcher does: without it 8 crashes, 8 times `explorer.exe` left and 8 times a registry value written just before lost; with it none of that. Rhino 7 in the Flatpak with `--stop`: the server crashed and `explorer.exe` stayed in 3 of 3 without the patch (the sandbox was still there after 60 s), in 0 of 4 with it (gone within 3 s, timed once). Rhino 8.38 and 9.3, stopped 3 times each: the value was lost and `explorer.exe` left in 6 of 6 without the patch, in 0 of 6 with it. The WebView2 test suite passes with this server.

### Patch 45: List Views: Clicks on Columns Left of the First
- **Subsystem**: `dlls/comctl32/listview.c` (also built as `comctl32_v6`)
- **Reported by**: ThomasAn, [McNeel forum](https://discourse.mcneel.com/t/rhino-on-linux/8820/1114)
- **Problem**: in Rhino 7's layer popup the visibility, lock and color icons did nothing, only the layer names could be clicked. The popup shows the name, the list view's first column, to the right of the icons. The hit test measured the click from the first column, but compared it with rectangles measured from the left edge, and found no item.
- **Fix**: for subitems the click is measured from the left edge too. Whether the click hits the item at all is still decided from the first column.
- **Checked**: Rhino 7.38 on a hidden screen: before, the icons do nothing; after, the bulb and the lock switch and the color square opens the color dialog. Wine's listview, header and treeview tests pass; the new listview test fails without the patch. Not compared with Windows. Not fixed: in lists with full row select and reordered columns, a click on the first column's icon, label or check box is still reported as beside it, as in Wine.

### Patch 46: Smooth Text in WPF Panels
- **Subsystem**: `dlls/dwrite`
- **Reported by**: ThomasAn, [McNeel forum](https://discourse.mcneel.com/t/rhino-on-linux/8820/1114)
- **Problem**: two faults in how DirectWrite draws text. Letters ran together ("ou", "hn", "ti"): WPF's default text mode uses fractional letter widths, but Wine drew the pixel letters embedded in its Tahoma, cut off to whole pixels. And the glyph cache didn't tell aliased bitmaps from antialiased ones, which have another size: a WPF window with both kinds of text crashed Rhino 7.
- **Fix**: glyphs are cached separately for aliased, antialiased and natural modes. The natural modes use the font's outlines (the embedded bitmap only for glyphs without an outline), placed at quarter pixels horizontally. The other modes look the same as before.
- **Checked**: in Rhino 7.38, a script that draws WPF text in all modes crashed Rhino in 2 of 2 runs before, and in 0 of 6 after (3 of them before the quarter-pixel positions were added, 3 with the final patch). Labels drawn at 11 to 13 px no longer run together. Tabs and panel titles in Rhino 7 and 8 are drawn slightly softer; Rhino 9 looks the same. Wine's dwrite tests give the same results with and without the patch. Not checked: 32-bit programs, vertical subpixel positions (not done), small Asian fonts with embedded bitmaps, and the reporter's own Bella panel, whose labels already looked right here at a smaller size.

### Patch 47: Drag-and-Drop Dialogs Stay Responsive
- **Subsystem**: `dlls/winex11.drv` (`event.c`, `window.c`, `x11drv.h`)
- **From**: dguedry's vstenv patch `winex11-xdnd-deferred-drop-11.17.patch` (for Cubase 14's import-options dialog), adapted to Wine 12.0-rc1 and this tree.
- **Problem**: `handle_xdnd_drop_event()` called `drag_drop_drop()` (and so `IDropTarget::Drop`) from inside the X11 event handler, with `current_event` set. `X11DRV_ProcessEvents()` then sets `mask = 0` ("don't process nested events") and returns FALSE. When the drop target opened a modal dialog from Drop, the dialog's own message loop received no X mouse or keyboard input, while every `MsgWaitForMultipleObjectsEx(0, NULL, 0, ...)` (WPF `Dispatcher.IsInputPending` in Rhino 9) busy-waited on the still-set `QS_DRIVER` queue bit. Dropping a `.gh` with missing plug-ins on Grasshopper's canvas therefore opened Unrecognized Objects at 99 % of one core and left the dialog unclickable; Ctrl+O did not reproduce it because it did not run inside an X event handler.
- **Fix**: `handle_xdnd_drop_event()` records the drop and posts `WM_X11DRV_XDND_DROP`; `x11drv_xdnd_deferred_drop()` runs `drag_drop_drop()` from the X11 driver's window-message handler in the normal message loop, after the X event handler has returned. For a copy or link drop, `XdndFinished` is sent immediately with the effect accepted at the last XdndPosition, so the source releases its drag instead of waiting for Drop to return; a move waits for the result. The message carries the source that still waits, because another file can be dropped while the dialog is open, and another drag is refused while a drop is still queued.
- **Checked** (by the contributor, @miscasquel, before the last two points): Rhino 9.2.26342.13001 with upstream launcher v1.5.73 and a Wine 12.0-rc1 runtime built with patches 02–47: XDND drop of `W1-FukasMilano.gh` (missing Stageloom and NGon_RH8) onto the Grasshopper canvas now sends XdndFinished in 10 ms, opens Unrecognized Objects at ~30 % of one core (down from 99 %), and the file opens when the dialog is closed by a real Win32 mouse click (100 ms) or by an X11 `WM_DELETE_WINDOW` ClientMessage sent while the dialog is open (100 ms); CPU settles to ~1–2 % after closing. Before the patch the same drop left the UI thread at 99 % with the dialog open and X input not processed. Not tested on Windows; the failure and fix are in Wine's X11 driver, and Windows does not run `IDropTarget::Drop` under X11's `current_event` guard. With the final patch, in Rhino 7, 8 and 9.3: a dropped file with a missing plug-in gets its answer after 0.01 s (none within 15 s before), the dialog's Close button works at once, and the UI thread uses 0 to 38 % of a core while the dialog is open (99 % before). A second file dropped while the dialog is open is answered and opens too.

### Patch 48: The Last Figure in `CloseAllFigures`
- **From**: @miscasquel (patches 48 to 51); the comparisons with Microsoft's `gdiplus.dll` below are the contributor's.
- **Subsystem**: `dlls/gdiplus/graphicspath.c`, with tests
- **Problem**: `GraphicsPath.CloseAllFigures` calls `GdipClosePathFigures`, which set `PathPointTypeCloseSubpath` on every subpath except the last. The closing segment of a figure was therefore not stroked. Grasshopper builds each component capsule, panel and text box as a rounded figure closed this way, so the left edge of every capsule was missing.
- **Fix**: close the last point of the path as well, as `GdipClosePathFigure` already does for one figure. Empty paths stay empty.
- **Checked**: the widened capsules in the native-vs-Wine canvas probe have their left edge (pixel diff max 37/255, mean 0.006); Wine's `graphicspath` tests pass with new cases for one, two and zero figures.

### Patch 49: Round Line Joins
- **Subsystem**: `dlls/gdiplus/graphicspath.c`, with tests
- **Problem**: `GdipWidenPath` logged `unimplemented line join 2` and drew every `LineJoinRound` corner as a bevel. Grasshopper uses round joins on component capsules.
- **Fix**: on the outside of a corner, emit the circular arc as cubic Beziers of at most 90 degrees each (GDI+ uses one cubic for a 43-degree corner and two for a 135-degree corner); the inside of the corner stays a bevel, matching GDI+.
- **Checked**: `GdipWidenPath` outlines of an open polyline and a closed triangle match Microsoft's `gdiplus.dll` point for point within 0.001. Wine's `graphicspath` tests pass, including the new round-join cases; the `joins` canvas scene stays within 13/255 per pixel (mean 0.046).

### Patch 50: Round and Triangular Dash Caps
- **Subsystem**: `dlls/gdiplus/graphicspath.c`, with tests
- **Problem**: `GdipWidenPath` added flat ends to every dash. Grasshopper draws tree wires with a custom dash pattern and `DashCapRound`, so its dashes had square ends and wrong visible lengths.
- **Fix**: when the dash cap is round or triangular, shorten each full dash at its far end by the pen width and widen it with caps of that kind, as GDI+ does. A dash no longer than the pen width becomes a dot of the pen width; the first dash keeps the line's start cap, a dash cut by the end of the path keeps the line's end cap, and flat dash caps take the old path unchanged.
- **Checked**: dash and gap positions match Microsoft's `gdiplus.dll` for custom patterns `{3, 0.5}`, `{0.5, 2}`, `{1, 1}`, `{2, 1}` and `{1.1, 2}` at widths 5, 10 and 20, for whole dashes, a line ending inside a dash (20, 25, 40, 50) and round/triangle caps. Wine's `graphicspath` tests pass, including the new dash-cap cases; the `tree` canvas scene (with patch 51) differs by at most 48/255 per pixel from Microsoft's DLL (mean 0.080).

### Patch 51: Compound Pens
- **Subsystem**: `dlls/gdiplus/graphicspath.c`, with tests; needs patches 49 and 50
- **Problem**: `GdipWidenPath` logged `unimplemented pen compoundline ... Solid line will be drawn instead`. Grasshopper draws list and tree wires with `Pen.CompoundArray`, so the two parallel strands of a list wire and the bands of a tree wire collapsed into one thick solid wire.
- **Fix**: each band is widened as its own region. On the outside of a corner a band's boundary follows the pen's join (miter, bevel or round); on the inside the offset edges meet in a miter, as GDI+ draws them, but only where both edges reach that point (at a hairpin it lies far outside the line; what GDI+ does there wasn't compared). Round and triangular line caps are added as full-width cap shapes after the bands, square caps extend the bands, and dashes use the same shortened/dot rules as patch 50 with full-width dash caps. Closed figures are widened as opposite-orientation boundary loops per band.
- **Checked**: straight, open, cornered, closed and dashed compound paths match Microsoft's `gdiplus.dll` outlines, including the round-join V, a closed rectangle, asymmetric and three-band arrays and round/triangle dash caps; pixel renders of the `list` and `tree` canvas scenes differ by at most 44 and 48 out of 255 (mean 0.087 and 0.080). Wine's `graphicspath` tests pass with the new compound cases (1367 tests, 0 failures); before the patch the simple compound line drew 4 points instead of 8 and the dashed tree line 12 instead of 59. In Rhino 9.2.26342.13001 / Grasshopper 1.0.0009, with the built-in GDI+ on a copy of the default prefix, the test definition showed complete component outlines, double list wires and round-capped dashed tree wires. With the final patches 48 to 51, a test picture with all pens, corners and hairpins is the same in Rhino 7, 8 and 9.3, without spikes. Repainting a Grasshopper canvas with 72 objects takes 10 to 23 % longer than before (15.0 to 15.5 ms became 17.6 to 18.6 ms at 100 % zoom), as more outlines are drawn. Not checked: big definitions.

### Patch 52: VisualARQ's Side Panels Aren't Black
- **Subsystem**: `server/window.c`
- **Problem**: the first time VisualARQ's Levels or Sections panel opened in Rhino's sidebar, its list was black and its toolbar showed what was there before, until another panel was opened and closed ([#24](https://github.com/Jabern/rhino-linux/issues/24)). The panel grows from an empty size: Wine invalidates the outer window while the windows inside are still empty, and VisualARQ then enlarges those with `SWP_NOREDRAW`. They got no update region, and the outer window paints nothing itself.
- **Fix**: when a child is shown, grows or moves with `SWP_NOREDRAW`, and its parent doesn't have `WS_CLIPCHILDREN`, the child takes over the part of the parent's pending update region that it newly covers, as if it had been there when the parent was invalidated. With nothing pending in the parent, or a parent that clips its children, `SWP_NOREDRAW` works as before.
- **Checked**: Rhino 8.38 with VisualARQ 3.13: both panels were black with a server without the patch, and are drawn at once with it. A small test program gives the expected update rectangles for growing, moving and showing a child, and none when nothing is pending. Wine's `user32` `msg` tests fail in the same places with and without the patch. The `win` tests vary from run to run in both cases (focus and mouse messages), and no test fails in every run with the patch only. Not checked: what Windows itself does in this case.

## Replaced in Wine 12.0-rc1

Wine implements the 64-bit OpenMP scheduling entry points that Rhino imports
from `vcomp140`, so patch 01 was removed. Patch 06 now only adds the
signature-length property that upstream's ECDSA import still omits.

## Removed in 1.5.11

Each of these was checked against what Rhino actually does, in Rhino 8 and Rhino 9, with a Wine built without it (start screen, menus, dialogs, the Script Editor, viewports and a Cycles render).

| Old # | What it did | Why it was removed |
|---|---|---|
| 02 | Capped thread pools at 64 workers (256 per process) and started at most one worker every 250 ms beyond the CPU count | Windows has no such caps, and work items that wait for each other can starve under them. Upstream already ends idle workers after 5 s; Rhino 8 had 49 to 51 threads with or without it. |
| 03 | Implemented `SetThreadIdealProcessorEx` | ntdll ignores the ideal processor anyway, so it only changed the return value; nothing called it while Rhino started or rendered with Cycles. |
| 10 | Added `SetDialogDpiChangeBehavior` and its relatives | Nothing in Rhino 8, Rhino 9 or the .NET runtime imports them. |
| 11 | Turned `DXGI_FORMAT_UNKNOWN` swap chains into `B8G8R8A8` | A workaround for Autodesk Revit, which Windows rejects; Rhino draws through DXVK's dxgi. |
| 13 | Put `services.exe` and its children in session 0 | For services that check their session (Go, .NET helpers). The Rhino prefixes run no services of their own (Edge Update is turned off), and Rhino 8 (which starts BITS) and WebView2 work without it. |
| 14 | `TaskDialog` over `MessageBox` in comctl32 v5 | Rhino.exe has a comctl32 v6 manifest and gets Wine's real `TaskDialog` from comctl32_v6; on Windows, v5 has none either. |
| 16 | Popups and overlays for Wine's Wayland driver | Rhino always runs on the X11 driver (`deploy-rhino.sh` sets it), and `install.sh` never applied it. |
| 17 | Start screen (`RhinoGreet`) changes: owner restacking in the server, splash window type, unsuffixed `GetWindowLongPtr`/`SetWindowLongPtr` exports | The start screen and menus (pixel for pixel) were the same without it in Rhino 8 and 9, and the Options dialog stayed above Rhino's window. It activated windows that weren't foreground, which patch 16 works against, and Windows has no unsuffixed exports (.NET finds the `W` and `A` names). |

Parts of other patches went too: patch 07 no longer has old 04's `text/uri-list` rewrite or old 18's full-window redraws (see patch 07), and patch 02 no longer blends bitmaps whose pixels it can't check, which could have made a 32-bit bitmap without alpha invisible.

## Old Numbers

| Old | New | | Old | New | | Old | New |
|---|---|---|---|---|---|---|---|
| 01 | 01 | | 19 | 21 | | 37 | 15 |
| 02 | removed | | 20 | 21 | | 38 | 15 |
| 03 | removed | | 21 | 08 | | 39 | 15 |
| 04 | 07 (in part) | | 22 | 09 | | 40 | 15 |
| 05 | 02 | | 23 | 07 | | 41 | 14 |
| 06 | 03 | | 24 | 10 | | 42 | 16 |
| 07 | 03 | | 25 | 07 | | 43 | 10 |
| 08 | 07 | | 26 | 07 | | 44 | 10 |
| 09 | 04 | | 27 | 10 | | 45 | 17 |
| 10 | removed | | 28 | 11 | | 46 | 18 |
| 11 | removed | | 29 | 03 | | 47 | 18 |
| 12 | 05 | | 30 | 07 | | 48 | 18 |
| 13 | removed | | 31 | 12 | | 49 | 19 |
| 14 | removed | | 32 | 13 | | 50 | 18 |
| 15 | 06 | | 33 | 07 | | 51 | 20 |
| 16 | removed | | 34 | 14 | | 52 | 21 |
| 17 | removed | | 35 | 07 | | 53 | 22 |
| 18 | 07 (in part) | | 36 | 15 | | 54 | 23 |
