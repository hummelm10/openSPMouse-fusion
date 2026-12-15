<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/branding/openspmouse-logo-dark.svg">
  <img src="assets/branding/openspmouse-logo-light.svg" alt="OpenSPMouse" width="600">
</picture>

# Fusion adapter

Private, independently developed Autodesk Fusion add-in for personal OpenSPMouse builds. This repository contains no Autodesk or 3Dconnexion SDK code or assets.

The add-in is GPL-3.0-only with the additional permission in [FUSION-EXCEPTION.md](FUSION-EXCEPTION.md). The mirrored repo logo artwork is dedicated under [CC0 1.0 Universal](https://creativecommons.org/publicdomain/zero/1.0/legalcode.en) to the extent a contributor holds copyright or related rights in it. It is kept separate from the OpenSPMouse core repository pending a public distribution review.

## Personal installation

For a single app-and-add-in installer built from clean, pushed commits, follow [the private release instructions](RELEASE.md#combined-personal-installer). The steps below also work with the ZIP bundle or a custom Fusion add-in folder.

1. Run the OpenSPMouse desktop app from the matching personal bundle.
2. Copy `OpenSPMouseFusion/` into `%APPDATA%\Autodesk\Autodesk Fusion 360\API\AddIns\` (or the `Autodesk Fusion\API\AddIns` folder used by newer Fusion installs).
3. In Fusion, open **Utilities → Scripts and Add-Ins**, select **OpenSPMouseFusion**, and run it. Startup is disabled in the manifest while live stability testing is incomplete.
4. Keep Fusion in the foreground and check that OpenSPMouse reports **Fusion add-in connected**. The add-in reconnects to `127.0.0.1:39030` if the desktop app restarts.

If the old 3DxWare integration is still active, disable or stop it before validating navigation so the two sources do not move the view twice. The add-in updates only the active viewport camera. It sends no design changes and does not bundle Autodesk or 3Dconnexion files.

The adapter currently accepts `fit`, `home`, `front`, `back`, `left`, `right`, `top`, `bottom`, and `iso` view commands. Axis direction and speed can be adjusted in the OpenSPMouse profile.

