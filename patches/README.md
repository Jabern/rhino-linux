# Wine Patches for Rhinoceros on Linux

This directory contains 40 topic patches for Wine 12.0-rc1 that make **McNeel Rhinoceros** run on Linux under X11 / Xwayland: viewports, WebView2 panels, Cloud Zoo sign-in, menus and window management. Patches that fix the same feature are kept as one patch. [docs/patches.md](../docs/patches.md) explains each patch and records which patches upstream Wine has replaced.

---

## Patch Index

| # | File | Component | Description |
|---|---|---|---|
| **02** | `02-win32u-menu-alpha-bitmaps.patch` | `win32u` | Menu item bitmaps with an alpha channel are blended: Rhino 9's menu icons had black squares around them. |
| **03** | `03-dcomp-dxgi-gpu-composition.patch` | `dcomp`, `dxgi`, `wined3d` | DirectComposition composed on the GPU with D3D11, up to `IDCompositionDevice3`, with windowless composition swap chains, for Edge WebView2 (Script Editor, Rhino 9's panels, Cloud Zoo sign-in). |
| **04** | `04-msvcp-throw-cpp-error.patch` | `msvcp90` and the `msvcp*` specs | `_Throw_Cpp_error` throws `std::system_error` instead of being a stub; RhinoCore.dll and many plug-ins import it. |
| **05** | `05-wbemprox-iwbemservices-marshal.patch` | `wbemprox` | `IWbemServices` aggregates the free-threaded marshaler: Rhino 8 marshals it to another apartment while it starts. |
| **06** | `06-ncrypt-ecdsa-p256.patch` | `ncrypt` | ECDSA P-256 keys report their signature length for Cloud Zoo sign-in. |
| **07** | `07-x11-child-window-composition.patch` | `winex11.drv`, `win32u`, `server` | Child windows composed into their top-level window: GL/Vulkan surfaces shown once their frame has landed (XDamage), kept through resizes, minimizing and restoring, paced at the monitor's rate under Xwayland; layered child windows; child windows of other processes (WebView2) placed, clipped and updated; the window tree in shared memory. |
| **08** | `08-gdiplus-flatten-s-curve-beziers.patch` | `gdiplus` | S-shaped Bezier curves are flattened into curves, not one straight line: Grasshopper's wires. |
| **09** | `09-mshtml-show-html-dialog.patch` | `mshtml`, `ieframe` | `ShowHTMLDialog` and `ShowHTMLDialogEx`, for RhinoScript's `Rhino.HtmlBox`. |
| **10** | `10-x11-follow-wm-frame.patch` | `winex11.drv` | Wine's caption height follows the window manager's title bar (not under Mutter and its forks, where it made Cinnamon exit), and managed windows are placed from their frame when the window manager moves it: maximizing lays a window out once, and Rhino's menus and toolbars take clicks after a maximize under Mutter and Muffin. |
| **11** | `11-x11-wm-class-from-env.patch` | `winex11.drv` | The X11 window class comes from `WINE_WM_CLASS`, so taskbars keep Rhino 7, 8 and 9 apart. |
| **12** | `12-x11-pointer-warps-while-dragging.patch` | `winex11.drv` | Pointer warps that Xwayland refuses while dragging are made up for, so rotating and panning don't spin; `WINE_DISABLE_CLIP_CURSOR` turns cursor clipping off. |
| **13** | `13-server-refuse-sibling-pid-namespaces.patch` | `server`, `ntdll` | The wineserver refuses processes of a sibling PID namespace (another Flatpak instance), whose ids it can't signal. |
| **14** | `14-opengl-alpha-window-formats.patch` | `winex11.drv`, `win32u`, `opengl32` | Window pixel formats with an alpha channel on EGL, and default framebuffer queries that describe them: Rhino's OpenGL viewports keep antialiasing, also on NVIDIA. With Gavin Metzler. |
| **15** | `15-faster-startup.patch` | `dwrite`, `ws2_32`, `kernelbase`, `combase`, `ntdll` | Rhino 8 ready in 6.4 s instead of 12.6 s: font files kept mapped, no stall on link-local metadata checks, module lookups on the own process in place, no spinning wait for COM local servers, faster environment lookups. |
| **16** | `16-x11-no-focus-steal-from-background.patch` | `winex11.drv` | Rhino no longer comes up and takes the focus while a script runs in the background. By Gavin Metzler. |
| **17** | `17-win32u-vulkan-acquire-stall.patch` | `win32u` | A Vulkan acquire without a time limit reports the swapchain out of date after 10 s without an image, instead of freezing. |
| **18** | `18-client-surfaces-follow-resizes.patch` | `winex11.drv`, `win32u` | GL/Vulkan surfaces follow resizes before their first present, and a window is repainted after its first present at a new size: Rhino 5's raster print preview, viewports drawn whole after maximizing. With krolaper and embedk. |
| **19** | `19-uxtheme-report-theme-with-classic-controls.patch` | `uxtheme` | With `ReportTheme`, WPF is told Aero is active while the controls stay classic: Rhino's WPF number fields follow the dark colors. |
| **20** | `20-riched20-line-scroll-by-row-height.patch` | `riched20` | `SB_LINEUP`/`SB_LINEDOWN` scroll by the rich edit control's rows: Rhino's command history no longer cuts off its newest line. By embedk. |
| **21** | `21-monitors.patch` | `win32u`, `winex11.drv` | Child windows aren't moved by a monitor's offset when maximized, nor into its work area by `SetWindowPlacement` (Rhino's maximized viewport no longer moves down by a top panel's height when the window is restored or maximized), the monitor at the root origin stays primary under Xwayland bridges, and monitors have no DPI of their own under X11, so a new interface size applies at once. |
| **22** | `22-shell32-iextractimage.patch` | `shell32`, `combase`, `include` | Thumbnails from `IExtractImage` handlers, also under a ProgID: Rhino's Libraries panel shows material previews. By embedk. |
| **23** | `23-win32u-kbd-layout-without-custom-lcid.patch` | `win32u`, `user32` | Keyboard layouts get US English when the locale has no LCID of its own (`en_DK`, `en_SE`): Rhino 9 no longer ends when one types in its command line. |
| **24** | `24-faster-technical-display-mode.patch` | `ntdll`, `win32u`, `user32`, `include` | The heap goes on to the next free list after 16 blocks too small, and `GetKeyState` reads the key state from shared memory without a system call: Rhino 7's first Technical frame takes 54 s instead of 6 minutes. |
| **25** | `25-ntdll-srw-release-without-waiters.patch` | `ntdll` | Releasing a shared SRW lock wakes nobody when no exclusive waiter is counted. |
| **26** | `26-msvcrt-qsort-word-swap.patch` | `msvcrt` | `qsort` swaps aligned elements 8 or 4 bytes at a time instead of byte by byte, with the same comparisons and order: Rhino 8's first Technical frame takes 11.3 s instead of 11.6 s. |
| **27** | `27-win32u-surface-switch-keeps-gl-vulkan-frames.patch` | `win32u` | When a window goes from its first surface to drawing directly, the old surface's bits are no longer copied over what its GL and Vulkan surfaces show: Rhino 9's dialogs (Select Color) no longer come up partly white until hovered. |
| **28** | `28-opengl32-ignore-sentinel-shader-names.patch` | `opengl32` | Deleting shader or program names 0 and ~0 does nothing and leaves no error, so applications that delete them unconditionally still link their programs. Other unknown names still produce an error. By krolaper. |
| **29** | `29-vcomp-static-loop-wrap.patch` | `vcomp` | Count 32-bit static OpenMP loops with extreme bounds without signed overflow, in `vcomp` and its test. |
| **30** | `30-winex11-unmanage-captionless-popups.patch` | `winex11.drv` | A window is checked again on its first show for whether the window manager should handle it: Rhino 9's autocomplete list (a WPF window that drops its caption before it is shown) opens under the command line on Niri instead of as a separate window. |
| **31** | `31-win32u-layered-window-client-surfaces.patch` | `win32u` | Windows drawn with `UpdateLayeredWindow` keep their whole surface when they have a GL or Vulkan surface (rendered offscreen by patch 07): Rhino 9's popup toolbars and tooltips were black on Wine 12. |
| **32** | `32-crypt32-utf16-base64-certificates.patch` | `crypt32` | `CryptQueryObject` reads certificates written as UTF-16 base64, as Windows does: Rhino loads its embedded McNeel root certificates that way to check that a plug-in is signed before it asks Cloud Zoo for the plug-in's license, so VisualARQ (and other plug-ins with Cloud Zoo licenses) stayed unlicensed. |
| **33** | `33-ntdll-exact-name-finds-hidden-folders.patch` | `ntdll` | A lookup of the exact name finds the prefix's own folder (and `/dev`, `/proc`, `/sys`), which directory listings leave out: the shell can parse `Z:` paths into the prefix, and Rhino 9 no longer crashes when it opens a model from the prefix's `drive_c` given on the command line. |
| **34** | `34-winex11-native-child-windows.patch` | `winex11.drv` | Child windows marked `__wine_x11_native_child` get an X window of their own that a Linux program draws into: WebView2-Linux's Chromium shows inside Rhino 8 and 9's web panels, hidden and clipped with them. From WebView2-Linux, rebased onto these patches. |
| **35** | `35-win32u-gpu-memory-size-dword.patch` | `win32u` | The 32-bit `HardwareInformation.MemorySize` registry value is capped at 4 GiB - 1, as on Windows, instead of wrapping: an 8 GiB GPU read 0, and WPF (Rhino 8 and 9's panels and dialogs) fell back to software rendering. From Revit on Linux (its patch 54). |
| **36** | `36-ntdll-getprocaddress-without-loader-lock.patch` | `ntdll` | `GetProcAddress` finds a plain export without waiting for the loader lock when another thread holds it, as Windows does: no deadlock between a thread in `GetProcAddress` and one holding the loader lock in its thread-detach notifications. Only for attached modules (v2). From Revit on Linux (its patch 47). |
| **37** | `37-ntdll-loader-lock-thread-exit.patch` | `ntdll` | A thread that exits while another thread runs thread-detach notifications no longer waits forever for the loader lock, and `GetModuleHandle` of a loaded DLL, forwarded exports, `RtlPcToFileHeader` and a `FreeLibrary` that isn't the last one don't wait for it either, as on Windows: a process no longer stays alive after its last window closes. Only for attached modules, forwards only to pinned targets (v2); each thread found in thread-detach notifications gets its own second, and a thread that exited without the lock is not given a grown TLS array (v3; a block it misses meanwhile is leaked, not freed). From Revit on Linux (its patch 53). |
| **38** | `38-winex11-child-x-windows-follow-setparent.patch` | `winex11.drv` | A child window with an X window of its own (patch 07; a WebView from patch 34) keeps it when it or a window above it gets another parent: it moves to the new nearest X parent, and waits in Wine's hidden parent while the old one is destroyed. A WebView in a panel no longer goes blank when the panel is docked or floated. v2: the window it moves into keeps its keys and clicks (Wine no longer watches it as a host window). v3: a panel docked back from a floating window that is destroyed at once keeps its page (the X windows still in a destroyed X window wait in the hidden parent), and a new window surface drops the old one's shape. v4: Edge's page docked back that way shows at once (it stayed black until the window was resized). From WebView2-Linux (its wine-patches/0001, v0.1.7). |
| **39** | `39-rgb9rast-wpf-software-3d.patch` | `rgb9rast` (new) | Adds `rgb9rast.dll`, the Direct3D 9 software rasterizer plug-in WPF loads to draw 3D in software mode. Without it, WPF's render thread fails and 3D views (e.g. Octopus) stay white with "Panels and dialogs: Software" ([issue #16](https://github.com/Jabern/rhino-linux/issues/16)). Wine's d3d9 and DXVK accept the registration and draw the software device on their own renderer. |
| **40** | `40-opengl32-color-index-bitmap-formats.patch` | `opengl32` | `ChoosePixelFormat` offers an RGBA format when a program asks for a color index one to draw on a bitmap, which Windows has and Linux drivers don't. VisualARQ draws the model's depth that way to find hidden lines: vector prints and PDFs of its Hidden display mode were blank ([issue #17](https://github.com/Jabern/rhino-linux/issues/17)). |
| **41** | `41-winex11-other-processes-frames-after-restore.patch` | `winex11.drv`, `win32u` | Pages of Microsoft's Edge WebView2 don't stay black after a program minimizes and restores their window: the browser's windows show their last frames again once the X window is mapped, and a frame that came while minimized isn't lost. |

---

## Applying Patches

To apply to an upstream Wine tree (Wine 12.0-rc1):

```bash
cd /path/to/wine
for p in /path/to/rhino-linux/patches/*.patch; do
    patch -p1 < "$p"
done
```
