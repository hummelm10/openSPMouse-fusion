<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/branding/openspmouse-logo-dark.svg">
  <img src="assets/branding/openspmouse-logo-light.svg" alt="OpenSPMouse" width="600">
</picture>

# Fusion adapter

Private, independently developed Autodesk Fusion add-in for personal OpenSPMouse builds. This repository contains no Autodesk or 3Dconnexion SDK code or assets.

The add-in is GPL-3.0-only with the additional permission in [FUSION-EXCEPTION.md](FUSION-EXCEPTION.md). The mirrored repo logo artwork is dedicated under [CC0 1.0 Universal](https://creativecommons.org/publicdomain/zero/1.0/legalcode.en) to the extent a contributor holds copyright or related rights in it. It is kept separate from the OpenSPMouse core repository pending a public distribution review.

## Personal installation

For a single app-and-add-in installer built from clean, pushed commits, follow [the local combined build instructions](RELEASE.md#local-combined-personal-installer). Keep the combined installer local and out of GitHub Releases. A [separate Fusion-only installer](RELEASE.md#fusion-only-installer-and-prerelease) can be published as a private prerelease; it requires a matching OpenSPMouse desktop build. Use one installer variant at a time. The steps below also work with the ZIP bundle or a custom Fusion add-in folder.

1. Run the OpenSPMouse desktop app from the matching personal bundle.
2. Copy `OpenSPMouseFusion/` into `%APPDATA%\Autodesk\Autodesk Fusion 360\API\AddIns\` (or the `Autodesk Fusion\API\AddIns` folder used by newer Fusion installs).
3. In Fusion, open **Utilities → Scripts and Add-Ins** and run **OpenSPMouseFusion** once. Its manifest requests automatic startup on later Fusion launches; check the dialog's startup toggle if your Fusion preference differs.
4. Keep Fusion in the foreground and check that OpenSPMouse reports **Fusion add-in connected**. The add-in reconnects to `127.0.0.1:39030` if the desktop app restarts.

Fusion may dismiss the Scripts and Add-Ins pane when **Run** is selected. The OpenSPMouse connection status confirms whether this add-in started; the pane closing by itself is not a failure.

If the old 3DxWare integration is still active, disable or stop it before validating navigation so the two sources do not move the view twice. Cap motion updates the active viewport camera. Mapped tool buttons start Fusion's native commands, which can change the design when you use them. The add-in does not bundle Autodesk or 3Dconnexion files.

The adapter accepts `fit`, `home`, `front`, `back`, `left`, `right`, `top`, `bottom`, `iso`, `roll90` (clockwise), and `roll90-ccw` (counterclockwise) view commands. It also accepts named `tool:<slug>` actions from its fixed allowlist of Fusion toolbar commands. The desktop app's action picker shows friendly tool names, so profile editing does not require native command IDs. The active Design tab, Sketch edit, 3D PCB workspace, or Package workspace changes the LCD function page; the base view buttons keep their camera actions. Axis direction and speed can be adjusted in the OpenSPMouse profile.

For matching desktop builds, each numbered tool or view request carries an ID. The add-in returns whether Fusion accepted the native command, whether it was unavailable in the current workspace or selection, or whether an exception occurred. This confirms command initiation, not completion of a modeling operation; the visible Fusion tool and resulting design remain the final check.

## Opt-in context diagnostic

To inspect a Fusion contextual environment such as Form, create an empty
`%LOCALAPPDATA%\OpenSPMouse\enable-fusion-context-probe` file **before**
starting or reloading the add-in. The add-in writes only workspace, toolbar,
edit-object, and command IDs plus Form-tab visibility flags to
`%LOCALAPPDATA%\OpenSPMouse\fusion-context-probe.json`. It keeps at most 64
state changes and writes them off Fusion's main thread. Remove the marker and
reload the add-in to turn the probe off. This diagnostic is disabled by default.

