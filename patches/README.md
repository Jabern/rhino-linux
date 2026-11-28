# Wine Patches for Rhinoceros on Linux

This directory contains 54 modular topic patches for Wine 11.20 (53 core patches for X11 / XWayland and 1 optional patch for pure Wayland) to run **McNeel Rhinoceros** on Linux with native performance, hardware-accelerated Direct3D 11 viewports, and Cloud Zoo licensing support.

---

## Patch Index

| # | File | Component | Description |
|---|---|---|---|
| **01** | `01-vcomp-dynamic-init-next-i8.patch` | `vcomp140` | Implements lock-free atomic CAS 64-bit dynamic loop scheduling (`_vcomp_for_dynamic_init_i8` and `_vcomp_for_dynamic_next_i8`) in builtin OpenMP. |
| **02** | `02-ntdll-threadpool-worker-leak.patch` | `ntdll` | Rate-limits threadpool worker creation under high-frequency asynchronous work bursts. |
| **03** | `03-set-thread-ideal-processor-ex.patch` | `kernelbase` | Implements `SetThreadIdealProcessorEx` stub required by modern compute runtimes. |
| **04** | `04-wine-x11-layered-and-depth-match.patch` | `winex11.drv` | Matches 32bpp TrueColor visual depth in X11, eliminating black borders around menus and floating toolbars. |
| **05** | `05-wine-menu-alpha-blend.patch` | `win32u` | Supports per-pixel alpha blending on Win32 menus and drop shadows. |
| **06** | `06-wine-dcomp-webview2-visual-hosting.patch` | `dcomp` / `dxgi` | Implements DirectComposition visual tree hosting (`CreateSwapChainForComposition` / `WM_WINE_DCOMP_SET_TARGET`) for Microsoft Edge WebView2 panels and Cloud Zoo. |
| **07** | `07-wine-dcomp-hidden-target-guards.patch` | `dcomp` | Guards against NULL/hidden targets during DirectComposition target teardown. |
| **08** | `08-wine-layered-child-windows.patch` | `win32u` | Maintains backing surfaces for `WS_EX_LAYERED` child windows. |
| **09** | `09-wine-msvcp-throw-cpp-error.patch` | `msvcp140` | Implements `__throw_cpp_error` in MSVCP runtimes. |
| **10** | `10-wine-user32-dialog-dpi-behavior.patch` | `user32` | Standard Win32 Per-Monitor DPI scaling behavior APIs for dialogs and property sheets. |
| **11** | `11-wine-dxgi-unknown-swapchain-format.patch` | `dxgi` | Handles swapchain creation on custom backbuffer pixel formats. |
| **12** | `12-wbemprox-iwbemservices-marshal.patch` | `wbemprox` | Implements `IWbemServices` marshaling for WMI hardware and GPU queries. |
| **13** | `13-wine-services-session0.patch` | `services` | Handles Session 0 process isolation for background licensing services. |
| **14** | `14-wine-comctl32-taskdialog.patch` | `comctl32` | Adds `TaskDialogIndirect` MessageBox compatibility wrapper with distinct button ID mapping. |
| **15** | `15-wine-ncrypt-ecdsa-p256.patch` | `ncrypt` | Implements NCrypt ECDSA P-256 key import for Cloud Zoo TLS token exchange. |
| **16** | `16-winewayland-popups-and-overlays.patch` | `winewayland.drv` | Adds pure Wayland popup and overlay compositing (optional, driver-specific). |
| **17** | `17-rhino-greet-x11-startup.patch` | `winex11.drv` / `win32u` / `server` | Exports unsuffixed Win64 `GetWindowLongPtr`/`SetWindowLongPtr`, enables managed `WS_EX_LAYERED` splash compositing with constant alpha blending, and preserves owned layered window restacking for native `RhinoGreet` fade transitions. |
| **18** | `18-x11-client-surface-repaint.patch` | `winex11.drv` / `win32u` | Presents offscreen DXVK client surfaces on idle window mapping via XDamage and invalidates parent on swapchain recreate. |
| **19** | `19-wine-multimonitor-child-maximize.patch` | `win32u` | Excludes child and MDI windows from monitor-offset calculations when maximized across secondary displays. |
| **20** | `20-wine-xrandr-primary-anchor.patch` | `winex11.drv` | Anchors primary monitor at root (0,0) in XRandR to prevent coordinate shifts and mouse input desync when Wayland compositors dynamically rotate the primary output. |
| **21** | `21-gdiplus-flatten-s-curve-beziers.patch` | `gdiplus` | Fixes Bezier flattening of S-shaped curves (control points on opposite sides of the chord), which were reduced to a straight line; restores curved Grasshopper wires. |
| **22** | `22-mshtml-show-html-dialog.patch` | `mshtml` / `ieframe` | Implements `ShowHTMLDialog`/`ShowHTMLDialogEx` (HTML dialogs with `dialogArguments`, `returnValue` and `window.close()`) for RhinoScript's `Rhino.HtmlBox`; fixes a missing AddRef in ieframe's `IEnumConnections::Next`. |
| **23** | `23-x11-stretch-last-frame-on-resize.patch` | `winex11.drv` | Prototype: while a child window's GL/Vulkan surface is resized, shows its last frame stretched (like `DXGI_SCALING_STRETCH`) instead of the black the X server fills new areas with. |
| **24** | `24-x11-follow-wm-frame-extents.patch` | `winex11.drv` | Prototype: reads the window manager's `_NET_FRAME_EXTENTS` and matches Wine's caption height to its title bar (runtime only), so maximizing or restoring lays the window out once instead of twice. |
| **25** | `25-x11-offscreen-first-frame.patch` | `winex11.drv` / `win32u` | Prototype: a new or reused offscreen surface is shown only once its first frame has landed (copied on its XDamage event, re-enabled on reuse), instead of copying it straight after `vkQueuePresentKHR` when it still holds black. |
| **26** | `26-x11-restore-frames-on-expose.patch` | `winex11.drv` | Prototype: on `Expose` (e.g. restoring a minimized window), copies every offscreen surface's last frame back at once, at its last on-screen position while the Win32 window is still minimized. |
| **27** | `27-x11-frame-extents-unscaled-only.patch` | `winex11.drv` | Patch 24 only follows the WM's title bar for unscaled (96 DPI) windows: the extents are physical pixels. |
| **28** | `28-x11-wm-class-from-env.patch` | `winex11.drv` | The window class (`WM_CLASS`) comes from `WINE_WM_CLASS` when set, so the taskbar keeps Rhino 7, 8 and 9 apart; all are `Rhino.exe`. |
| **29** | `29-dcomp-dxgi-gpu-composition.patch` | `dcomp` / `dxgi` / `wined3d` | DirectComposition composed on the GPU with D3D11, up to `IDCompositionDevice3`, with windowless composition swap chains; replaces what patches 06 and 07 did, so Edge WebView2 composes on the GPU instead of in software. |
| **30** | `30-cross-process-child-windows.patch` | `win32u` / `winex11.drv` / `server` | Child windows of other processes (WebView2 in Rhino) placed, clipped, updated and shown again as on Windows; the parent doesn't draw over what they draw with a pixel format; window tree in shared memory. |
| **31** | `31-x11-pointer-warps-while-dragging.patch` | `winex11.drv` | Carries on from pointer warps that Xwayland refuses while dragging, so rotating and panning viewports don't spin. |
| **32** | `32-server-refuse-sibling-pid-namespaces.patch` | `server` / `ntdll` | Refuses sharing a wineserver with processes of a sibling PID namespace (another Flatpak instance), whose ids it can't signal. |
| **33** | `33-x11-frame-landed-per-surface.patch` | `winex11.drv` / `win32u` | A damage event counts as a frame only for the surface it is for, once the application presented to it: WPF menus and popups no longer come up black. |
| **34** | `34-x11-egl-alpha-window-formats.patch` | `winex11.drv` / `win32u` | Window pixel formats with an alpha channel on EGL, as Windows drivers offer: Rhino's OpenGL viewports (tested with Rhino 8) list their antialiasing modes again and keep antialiasing after showing a layout. |
| **35** | `35-x11-offscreen-surfaces-toplevel-pacing.patch` | `winex11.drv` | Offscreen GL/Vulkan surfaces (child windows such as viewports) are kept inside their top-level window, so Xwayland paces their vsync at the monitor's rate instead of about 60 Hz; their last frame is kept to show again when the window is restored. |
| **36** | `36-dwrite-keep-recent-font-streams.patch` | `dwrite` | DirectWrite keeps the 32 font files it used last mapped instead of reopening each one for every question: 43,000 font file opens down to 4,000 while Rhino 8 starts, 2.7 s sooner. |
| **37** | `37-ws2_32-linklocal-unreachable.patch` | `ws2_32` | With `WINE_LINKLOCAL_UNREACHABLE=1` (set by the launcher off cloud machines), connects to link-local IPv4 addresses fail at once instead of waiting for a gateway that drops them: Rhino 8's EC2 metadata check no longer stalls startup for 3 s. |
| **38** | `38-kernelbase-own-process-modules.patch` | `kernelbase` | `EnumProcessModules` and module-name lookups through a real handle to the own process read the loader list in place, as for `GetCurrentProcess()`, instead of one wineserver round trip per entry (74,000 while Rhino 8 starts). |
| **39** | `39-combase-local-server-wait.patch` | `combase` | Waiting for an out-of-process COM server (a service such as BITS) to register its class no longer spins a CPU core for a second at a time; the class is used as soon as it's registered (BITS: over a second to 60 ms). |
| **40** | `40-ntdll-environment-scan.patch` | `ntdll` | Environment lookups find the end of each string four characters at a time; .NET's JIT makes two lookups per compiled method. |
| **41** | `41-opengl32-default-fbo-attachment-queries.patch` | `opengl32` | Attachment queries on the default framebuffer (`glGetFramebufferAttachmentParameteriv`) of a window drawn through Wine's framebuffer object, as patch 34 does on NVIDIA, describe that framebuffer object (its alpha channel, depth, samples) instead of the host window surface without alpha: Rhino's OpenGL viewports keep antialiasing after showing a layout with NVIDIA's own driver. |
| **42** | `42-x11-no-focus-steal-from-background.patch` | `winex11.drv` | Rhino no longer pops up and takes the focus while a script runs in the background: when a Wayland window has the focus, no Wine window stays foreground, and a minimized window isn't restored just because the application activates it. |
| **43** | `43-x11-no-frame-extents-under-mutter.patch` | `winex11.drv` | Under Mutter and its forks (Cinnamon's Muffin, GNOME Shell) Wine keeps its own caption height instead of following the window manager's title bar (patch 24): the change re-decorated windows being destroyed, and Cinnamon exited, leaving the desktop without panel, window controls or keyboard while Rhino was installed. |
| **44** | `44-x11-place-windows-from-moved-frame.patch` | `winex11.drv` | A window maximized after a resize under Mutter or Cinnamon's Muffin kept its restored position in Wine (these window managers send no synthetic `ConfigureNotify` for a move with a resize): Rhino's menu bar and toolbars ignored the mouse while the viewports still worked. Managed windows are now placed from their frame when the window manager moves it. |
| **45** | `45-win32u-vulkan-acquire-stall.patch` | `win32u` | A Vulkan acquire that waits without a time limit gives up after 10 s without an image and reports the swapchain out of date, so DXVK recreates it instead of the application freezing (Rhino froze once with black windows, its present thread stuck in `vkAcquireNextImageKHR`). |
| **46** | `46-x11-sync-client-window-resize.patch` | `winex11.drv` | Wine waits for the X server to apply a client window resize, so a GL driver that asks the server for the size (Mesa GLX) draws at the new size when an application resizes a window and reads the pixels back without swapping. By krolaper. |
| **47** | `47-x11-egl-recreate-surface-on-resize.patch` | `winex11.drv` | EGL: a resized window that never swapped its buffers gets a new `EGLSurface` at its new size (Mesa only follows the size on a swap). Rhino 5's raster print preview ("Image File" destination) is no longer black outside a 50x50 px tile. By krolaper. |
| **48** | `48-win32u-resize-unpresented-framebuffer.patch` | `win32u` | Same Rhino 5 print preview on NVIDIA and with window formats that have alpha (patch 34): a framebuffer surface that never presented a frame follows a resize at once instead of waiting for its first present. |
| **49** | `49-uxtheme-report-theme-with-classic-controls.patch` | `uxtheme` | Rhino's dark mode: with `ReportTheme` set for Rhino.exe (the launcher does), WPF is told Windows' Aero theme is active while the controls stay classic with the dark colors, so it loads its Windows 10/11 styles. The number fields of Rhino's WPF panels (Rhino Render's Throttle, Seed, Samples, ...) were white with light text. |
| **50** | `50-win32u-repaint-after-client-surface-resize.patch` | `win32u` | A window whose GL/Vulkan client surface changed size is invalidated once after its first present at the new size, which the host drawable may not have followed yet: maximizing a viewport (double-click on its title) no longer leaves the newly shown part black until the next redraw. By embedk. |
| **51** | `51-riched20-line-scroll-by-row-height.patch` | `riched20` | `SB_LINEUP`/`SB_LINEDOWN` scroll a rich edit control by its rows instead of the default style's height, which fell back to 24 px while unmeasured: Rhino's command history (it scrolls to the bottom, then one line up) no longer shows its newest line cut off. By embedk. |
| **52** | `52-x11-monitor-dpi-follows-process.patch` | `winex11.drv` | Monitors have no DPI of their own under X11, so each process uses its system DPI (`LogPixels` when it starts) for them too. They kept the system DPI of the process that set up the session's display cache: after a change of Rhino on Linux's Interface size, Rhino often came up at the old size, or with menus, toolbars and panels at different sizes and black areas, until every Wine process of the prefix had ended. |
| **53** | `53-shell32-iextractimage.patch` | `shell32`, `combase`, `include` | Thumbnails from shell extension handlers: `IExtractImage` and `IExtractImage2` get a COM proxy, a handler registered under the file type's ProgID is found too, and an in-process `HBITMAP` is unmarshalled as the 4 bytes it was marshalled as on 64-bit. Rhino's Libraries panel shows material previews instead of generic file icons. By embedk. |
| **54** | `54-win32u-kbd-layout-without-custom-lcid.patch` | `win32u`, `user32` | Keyboard layouts get US English when the user locale has no LCID of its own (`en_DK`, `en_SE`, ...: `LOCALE_CUSTOM_UNSPECIFIED`). .NET made a culture of the layout's language and failed: Rhino 9 ended as soon as one typed in its command line. |

---

## Applying Patches

To apply to an upstream Wine tree (Wine 11.20):

```bash
cd /path/to/wine

# Standard patch series for X11 / XWayland (all except Patch 16):
for p in /path/to/rhino-linux/patches/{0[1-9],1[0-5],1[7-9],[2-9][0-9]}-*.patch; do
    patch -p1 < "$p"
done

# Optional: include pure Wayland driver patch 16
# patch -p1 < /path/to/rhino-linux/patches/16-winewayland-popups-and-overlays.patch
```
