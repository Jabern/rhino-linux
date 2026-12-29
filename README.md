# Rhino on Linux

Run McNeel's **Rhinoceros 7, 8 and 9** on Linux, with hardware-accelerated
viewports, Cloud Zoo sign-in, plug-ins and GPU rendering. Rhino on Linux sets up
a patched [Wine](https://www.winehq.org) for Rhino and looks after it for you.

![Rhino 8 on Linux (KDE Plasma, CachyOS): Bella renders a diamond ring in its window, its live preview fills the Perspective viewport, and a terminal shows the system](docs/images/bella-ring-on-linux.jpg)

*Rhino 8 on CachyOS with KDE Plasma, rendering Bella's ring sample scene with the Bella plug-in.*

## What you need

- **A Rhino installer and license** from McNeel. Download the Windows installer
  (`rhino_en-us_8….exe`) from [rhino3d.com](https://www.rhino3d.com/download/);
  the evaluation works too.
- **A 64-bit Intel or AMD computer** with a graphics card and driver that support
  Vulkan (NVIDIA, AMD or Intel).
- **About 8 GB of free space** per Rhino version.
- **Any desktop Linux.** KDE Plasma, GNOME and Cinnamon (Linux Mint) work out of
  the box; tiling window managers need [a few window rules](docs/tiling-window-managers.md).

## Install

### The easy way: the app

1. Download [**RhinoOnLinux.flatpak**](https://github.com/Jabern/rhino-linux/releases/latest/download/RhinoOnLinux.flatpak).
2. Double-click it. Your software center (GNOME Software, Discover, …) installs it.
3. Open **Rhino on Linux** from your applications menu, click **Get Started**,
   and pick the Rhino installer you downloaded. The app checks your computer,
   installs Rhino and shows its progress. You never need a terminal.

<p align="center">
  <img src="docs/images/app-welcome.png" width="200" alt="Welcome page of the Rhino on Linux app with a Get Started button">
  <img src="docs/images/app-check.png" width="200" alt="Check page: 3D graphics, free space, tools and ntsync all marked as fine">
  <img src="docs/images/app-installer.png" width="200" alt="Installer page: the Rhino 8 installer found in Downloads, with an Install Rhino 8 button">
  <img src="docs/images/app-home.png" width="200" alt="Home page once Rhino 8 is installed: Open Rhino, install another Rhino version, install a plug-in, and maintenance actions">
</p>

If double-clicking the file opens nothing, install it from a terminal instead,
either from the download or straight from our signed Flatpak repository:

```bash
flatpak install --user ~/Downloads/RhinoOnLinux.flatpak
# or
flatpak install --user https://jabern.github.io/rhino-linux/rhino-on-linux.flatpakref
```

**Linux Mint:** its Software Manager doesn't open `.flatpak` files, so use one of
the two commands. If **Rhino on Linux** isn't in the menu afterwards, log out
and back in, or start it with `flatpak run io.github.jabern.RhinoOnLinux`.

The Flatpak brings everything it needs and works the same on every
distribution, old or new.

### From a terminal

```bash
git clone https://github.com/Jabern/rhino-linux.git
cd rhino-linux
./install.sh --installer ~/Downloads/rhino_en-us_8.xx.exe
```

`install.sh` downloads our pre-built Wine runtime (about 170 MB) from GitHub
Releases, so nothing is compiled. Add `--deps` to have it install the system
packages it needs (Vulkan, cabextract, …) with your package manager.

The pre-built runtime needs a distribution from 2023 or later (glibc 2.38 or
newer: Ubuntu 24.04, Fedora 39, Debian 13, current Arch, Linux Mint 22). On older
systems such as Ubuntu 22.04 or Debian 12, use the Flatpak. `ldd --version`
shows your glibc version.

You can also run the app without Flatpak, straight from this folder, with
`python3 tools/rhino-on-linux.py`. It needs Python with GTK 4 and libadwaita 1.5
or newer:
- **Arch / Manjaro**: `sudo pacman -S --needed python-gobject gtk4 libadwaita`
- **Ubuntu / Debian / Mint**: `sudo apt install python3-gi gir1.2-gtk-4.0 gir1.2-adw-1`
- **Fedora**: `sudo dnf install python3-gobject gtk4 libadwaita`

## Using Rhino

Open **Rhino** from your applications menu, or double-click a `.3dm` file. You
open and save models anywhere, on any drive, as on Windows. From a terminal:

```bash
rhino-linux                 # the newest installed Rhino
rhino-linux model.3dm       # open a model
rhino-linux --version 8     # a given version (rhino-7, rhino-8, rhino-9 do the same)
rhino-linux --stop          # close every Rhino that is running
rhino-linux --version 9 --prepare   # compile shaders and .NET code ahead (see below)
```

With the Flatpak, the same commands are
`flatpak run --command=rhino-linux io.github.jabern.RhinoOnLinux …`.

### Rhino 7, 8 and 9 side by side

Install as many versions as you like: **Install another Rhino version** in the
app, or `./install.sh --installer` once per installer. Each version gets its own
Windows environment, so they never interfere, and each can be repaired or removed
on its own. Rhino 7 runs on Microsoft's .NET Framework 4.8, which makes its first
installation take 30 to 60 minutes.

In Rhino 7, web pages from `www.rhino3d.com` and `docs.mcneel.com` run their
scripts in Wine's browser engine, so the Help panel no longer holds up Rhino while
it loads. To turn that off, set `https` to `3` for both sites under
`HKCU\Software\Microsoft\Windows\CurrentVersion\Internet Settings\ZoneMap\Domains`
in Rhino 7's registry.

## Settings

The app's home page has a few settings. Each one also works as a variable when
starting Rhino from a terminal, for example `RHINO_SCALE=150 rhino-linux`.

| Setting | What it does | Variable |
|---|---|---|
| **Interface size** | Rhino's menus, toolbars and panels at 100 to 300 %, as Windows' display scaling, for large or high-resolution screens | `RHINO_SCALE=150` |
| **Windows colors** | **Dark** makes the menus, message boxes and file dialogs dark too, to go with Rhino's dark mode (Tools › Options › Appearance › Colors: Dark) | `RHINO_COLORS=dark` |
| **Graphics card** | with several graphics cards, the one Rhino draws with (it can hang at its start screen on the wrong one) | `RHINO_GPU=4080` (part of its name) |
| **OpenGL** | your driver's own OpenGL, or [Zink](https://docs.mesa3d.org/drivers/zink.html) (Mesa's OpenGL on Vulkan) for the viewports of Rhino 7 and 8 | `RHINO_GL=zink` |
| **Web panels** | the browser behind Rhino 8 and 9's Script Editor, web panels and account sign-in: [WebView2-Linux](https://github.com/Jabern/WebView2-Linux) (a Linux Chromium embedded by Wine, the default), or Microsoft's Edge WebView2 running in Wine | `RHINO_WEBVIEW=edge` |
| **Panels and dialogs** | Rhino's WPF panels and dialogs on the GPU (the default), or drawn in software if they flicker, stay black or crash Rhino (WPF 3D views in plug-ins, e.g. Octopus, still use the GPU) | `RHINO_WPF=software` |

With **Dark** Windows colors, the file names and tabs of Rhino's start screen are
hard to read: Rhino draws that window white and its text in the Windows colors,
which are dark-mode colors here (on Windows, dark mode leaves them light). A
known limitation; the rest of the window works as usual. Switch dark mode on or
off with this setting rather than winecfg's *WinRT theme*.

Once chosen, the **Interface size** replaces winecfg's *Screen resolution* each
time Rhino starts. Between 100 and 200 % (most visibly at 175 %), some labels
show uneven gaps between their letters, such as "Disa ble"; 200 % draws them
evenly. Another known limitation, of Wine's text at those sizes.

Settings apply from Rhino's next start. Turn on *Expert mode* in the app's menu
for the Wine side of things: winecfg, the registry editor, the DXVK settings and
the prefix folder.

## Plug-ins

Rhino's own Package Manager (`_PackageManager` in Rhino) works as on Windows. For
plug-ins you download yourself, use **Install a plug-in…** in the app, drop the
file on its window, or double-click it in your file manager:

| File | What happens |
|---|---|
| `.rhi` | McNeel's Rhino Installer Engine installs it, the same tool Windows uses |
| `.yak` | Rhino's package manager installs it from the file |
| `.gha`, `.ghuser` | copied into Grasshopper's Libraries or UserObjects folder |
| `.exe`, `.msi` | the plug-in's own installer runs, inside Rhino's Windows environment |
| `.zip` | unpacked first, then installed as above |

Close Rhino before installing; the app offers to close it for you. From a
terminal: `tools/install-plugin.sh bella_rhino-26.4.0-win32.zip`.

The picture at the top is [Bella](https://bellarender.com), installed this way from
its download `.zip`. Plug-ins that install a Windows driver, such as a USB license
dongle, don't work under Wine.

### 3Dconnexion SpaceMouse

Tested with a SpacePilot Pro by alexander_rollay on the McNeel forum:

1. Let Rhino read the SpaceMouse. Wine passes it to Rhino through its
   `/dev/hidraw` device, which only root can open on most systems. Our udev rule
   gives it to you, and tells Linux not to use it as an ordinary mouse too (the
   cursor would drift while you navigate). From this folder:

   ```bash
   sudo install -m 644 tools/70-rhino-3d-mouse.rules /etc/udev/rules.d/
   sudo udevadm control --reload && sudo udevadm trigger
   ```

   Then unplug the SpaceMouse and plug it back in. With the app, the home page
   shows this step, with the command to copy, while a SpaceMouse is plugged in
   that Rhino can't read. FreeCAD and Blender keep working through spacenavd.
2. In Rhino 8, run `PlugInManager`, click **Install…** and pick
   `C:\Program Files\Rhino 8\Plug-ins\3dxrhino.rhp` (Rhino 7: its own folder).
   Rhino 9 leaves 3D mice to 3Dconnexion's 3DxWare, which doesn't run under
   Wine; Rhino on Linux turns on its legacy plug-in instead
   (`Rhino.Options.SpaceBall.UseLegacy` in Tools › Options › Advanced) from
   Rhino's second start, after Rhino has written its settings once.

## Updating and uninstalling

**Update** in the app, your software center or `flatpak update` brings new
versions, signed by this project. Versions 1.4.1 and older, installed from a
downloaded file, have no update source yet: **Update** in the app downloads the
new version once, and later updates come by themselves. Without Flatpak, run
`git pull` and `./install.sh` again.

**Uninstall** in the app removes Rhino and everything it installed.
`flatpak uninstall --delete-data io.github.jabern.RhinoOnLinux` removes the app
too. The Flatpak keeps Rhino and its Windows environments in
`~/.var/app/io.github.jabern.RhinoOnLinux/`; a terminal install keeps them in
`~/.wine-rhino7`, `~/.wine-rhino8` and `~/.wine-rhino9`.

## Troubleshooting

### If Rhino crashes

A window opens that says which part crashed (web panels, WPF panels, 3D graphics or a
plug-in; it says so when that is a guess) and offers to restart Rhino, once with
another setting for that part where there is one. **Report on GitHub** opens an issue with
the versions, your graphics card and the crash text filled in, which you can read before
you submit it; **Save the report** writes the same to a file. Nothing is sent by itself.
Names, email addresses and paths to your files are taken out. `RHINO_CRASH_WINDOW=0`
turns the window off.

- **Something broke after an update or a crash**: **Repair** in the app sets
  up Rhino's Windows environment again, without losing your files, settings or
  sign-in.
- **Rhino hangs at its start screen** on a computer with several graphics cards:
  choose the card your monitor is connected to under **Graphics card**.
- **Rhino pauses the first time it draws a display mode or a new kind of object**,
  for example after installing Rhino or updating the graphics driver: the driver is
  compiling shaders, once. **Prepare for a smooth start** in the app, or
  `rhino-linux --version N --prepare`, has Rhino open by itself, draw each display
  mode and close, so this happens ahead. Rhino must be signed in for that, so the app
  offers it on its home page once you've used Rhino. For Rhino 8 and 9 it also
  precompiles Rhino's .NET code with Microsoft's crossgen2 (downloaded once, about
  12 MB): the app does that right after installing Rhino; `--prepare=shaders` skips it.
- **Rhino is stuck or won't open again**: **Close Rhino** in the app, or
  `rhino-linux --stop`.
- **Cloud Zoo sign-in doesn't come back to Rhino**: start Rhino with
  `rhino-linux --fresh`.
- **No printers in Rhino's Print dialog**: printing goes through CUPS. Install
  your distribution's CUPS client library (`libcups2`, `cups-libs`), and `cups-pdf`
  for a "print to PDF" printer.
- **Viewports freeze for a few seconds on NVIDIA**: a driver fault (`Xid 109` in
  `journalctl -k`); NVIDIA's own OpenGL recovers from it, Zink doesn't, which is why
  Zink isn't the default.
- **Still stuck?** Ask in the
  [McNeel forum thread](https://discourse.mcneel.com/t/rhino-on-linux/8820) or
  [open an issue](https://github.com/Jabern/rhino-linux/issues), with your
  distribution, desktop, graphics card and Rhino version.

## GPU rendering on NVIDIA

Rhino Render and the Raytraced display mode (Cycles) render on NVIDIA GPUs with
CUDA or OptiX. When the setup finds the NVIDIA driver, it adds `nvcuda` and
`nvoptix` from [nvidia-libs](https://github.com/SveSop/nvidia-libs), which pass
Rhino's calls to the Linux driver. In Rhino, pick the GPU under
**Tools › Options › Rhino Render**, in **Device settings**.

- Needs the proprietary NVIDIA driver; the Flatpak gets CUDA and OptiX from its
  NVIDIA driver extension.
- The first Raytraced start on OptiX shows "Uploading" for about half a minute
  while the driver compiles its kernels; later starts are quick.
- To skip this step, run the setup with `RHINO_NO_CUDA=1`.

### AMD GPUs

Rhino Render and Raytraced also render on AMD GPUs (Vega and newer) through HIP. For a
GPU Rhino's Cycles supports, Rhino on Linux downloads AMD's HIP runtime, about 45 MB;
the runtime brings a [bridge](gpu-bridges/README.md) that passes Cycles' calls to it.
Then pick the GPU under **Tools › Options › Rhino Render**, in **Device settings**.

- It's on by default when the setup finds such a GPU; turn it off with the app's
  **Render with the AMD GPU** switch, or `RHINO_HIP=0`.
- Needs the kernel's `amdgpu` driver with GPU compute (`/dev/kfd`), as every recent
  distribution has.
- New and not yet confirmed on real cards: if you try it, please tell us how it went
  in the [forum thread](https://discourse.mcneel.com/t/rhino-on-linux/8820) or an
  [issue](https://github.com/Jabern/rhino-linux/issues), with your card and distribution.

### Intel Arc GPUs (testing)

Rhino's Cycles also renders on Intel Arc GPUs (oneAPI), through a bridge that needs
the Level Zero loader and Intel's compute runtime on your system (`level-zero-loader`
and `intel-compute-runtime`, or `libze1` and `intel-opencl-icd` on Ubuntu; not in
the Flatpak). It is new and not yet confirmed on real cards, so turn it on yourself:

```bash
RHINO_GPU_BRIDGES=1 rhino-linux
```

Then pick the GPU under **Tools › Options › Rhino Render**, in **Device settings**.

## What the patches do

Stock Wine crashes, shows blank panels or misplaces windows with Rhino. This
project keeps 50 patches for Wine 12.0-rc1 (in [`patches/`](patches)), one per
feature they fix:

- **Grasshopper canvas**: curved wires, the left edge of components and panels,
  rounded corners, round and triangular dash caps and compound (list and tree)
  wires are drawn as on Windows with Wine's built-in GDI+, with no native
  `gdiplus.dll` needed.
- **Stability and speed**: `std::system_error`, a Vulkan
  acquire that can't freeze Rhino, faster start (Rhino 8 ready in about 6 s
  instead of 12.6 s), Rhino 7's Technical display mode (its first frame in 54 s
  instead of 6 minutes), Rhino 9 opening models stored in the prefix, WPF
  drawn on the GPU when it has more than 4 GiB, and two loader-lock deadlocks
  that Revit on Linux hit (a model open hung in 2 of 3 tries without the fix)
  no longer happen.
- **Cloud Zoo, licensing and the Script Editor**: WebView2 with GPU
  DirectComposition, ECDSA sign-in keys, WMI across apartments, HTML dialogs,
  Cloud Zoo licenses for plug-ins such as VisualARQ.
- **Windows and menus**: layered and child windows, menu icons, popups, focus,
  maximizing and window placement under KWin, Mutter and Cinnamon, the command
  history, interface sizes that apply at once, material previews in the
  Libraries panel, typing with `en_DK` and similar locales, Rhino 9 dialogs that
  open fully drawn.
- **Viewports**: Vulkan and OpenGL surfaces that redraw on resize without black
  frames (also when a viewport is maximized), antialiasing on NVIDIA, smooth
  frame pacing under Xwayland, rotating and panning when Xwayland refuses
  pointer warps, raster printing (Rhino 5).
- **Multi-monitor**: monitor offsets, and a primary monitor that stays put under
  Xwayland bridges such as `xwayland-satellite`.

[docs/patches.md](docs/patches.md) explains each patch, and
[patches/README.md](patches/README.md) lists them all.

### Building Wine yourself

`./install.sh --build-wine` compiles Wine with the patches instead of downloading
it (needs `bison`, `flex`, `gcc`, `mingw-w64` and the X11 development headers).
By hand:

```bash
git clone --branch wine-12.0-rc1 https://gitlab.winehq.org/wine/wine.git ~/src/wine
cd ~/src/wine
for p in /path/to/rhino-linux/patches/*.patch; do patch -p1 < "$p"; done
mkdir ~/src/build-wine && cd ~/src/build-wine
../wine/configure --enable-archs=i386,x86_64 --prefix=/opt/wine-rhino --without-capi
make -j"$(nproc)" && sudo make install
cd /path/to/rhino-linux
./tools/deploy-rhino.sh --prefix ~/.wine-rhino8 --wine /opt/wine-rhino/bin/wine
```

To build the Flatpak from this repository:

```bash
flatpak install --user flathub org.flatpak.Builder
flatpak run org.flatpak.Builder --user --install --install-deps-from=flathub \
    --force-clean build-flatpak flatpak/io.github.jabern.RhinoOnLinux.yml
```

## Credits & Acknowledgements

- Thanks to [ItHasLegs](https://github.com/ItHasLegs/rhino8-wine) for researching the early `uxtheme` dark-mode crash (now upstream in Wine 11.14) and for the `--fresh` wineserver restart concept to clear stale HTTP state for Cloud Zoo OAuth licensing.
- Rhino 7's .NET Framework setup comes from [Rhino7-Linux](https://github.com/JonasPedrotti/Rhino7-Linux) by Jonas Pedrotti.
- [Zink](https://docs.mesa3d.org/drivers/zink.html), Mesa's OpenGL on Vulkan, started by Erik Faye-Lund and developed by Mike Blumenkrantz and the Mesa contributors, is available for the OpenGL viewports.
- [DXVK](https://github.com/doitsujin/dxvk) by Philip Rebohle and contributors runs Rhino's Direct3D, and [nvidia-libs](https://github.com/SveSop/nvidia-libs) by SveSop brings CUDA and OptiX to Rhino Render.
- Thanks to [eqeka](https://github.com/eqeka) for testing, and for tracking down the straight Grasshopper wires (fixed in Patch 08) and the Grasshopper menu focus issue on Niri.
- Thanks to [Gavin Metzler](https://github.com/gavinmetzler) for the NVIDIA antialiasing part of Patch 14 (kept after a layout) and Patch 16 (no focus stealing from the background), and for his testing and bug reports.
- Thanks to [krolaper](https://github.com/krolaper) for the Rhino 5 raster print preview fixes in Patch 18, for Patch 28 (deleting shader names 0 and ~0) and for finding that the runtime was built without CUPS printing.
- Thanks to [embedk](https://github.com/embedk) for the maximized viewports drawn whole in Patch 18, Patch 20 (the command history scrolls by its rows) and Patch 22 (material previews in the Libraries panel), and for finding the crash that Patch 23 fixes.
- Thanks to [Vk-2208](https://github.com/Vk-2208) for tracking down why Rhino 9's autocomplete list opened as a second window on Niri (fixed in Patch 30).
- Thanks to alexander_rollay for the 3Dconnexion SpaceMouse setup, and to the McNeel forum testers whose reports led to the 1.5 fixes.
- The ring scene in the picture at the top is one of [Bella's sample scenes](https://bellarender.com/scenes/).

## License

- Patches in `patches/` follow Wine's LGPL 2.1+ license.
- Scripts and configs are MIT.
