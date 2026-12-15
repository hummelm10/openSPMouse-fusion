# Private personal release

The private `hummelm10/openSPMouse-fusion` repository holds the Fusion add-in and the personal release asset. The core lives in the separate `hummelm10/openSPMouse` repository and can be public independently. The Fusion repository and every release containing its add-in must remain private. The core repository ignores this checkout as `fusion-private/`.

After committing and pushing both repositories, run from PowerShell:

```powershell
./tools/Publish-Personal.ps1 -Version 0.1.0
```

This builds a self-contained Windows x64 archive in ignored `artifacts/`. It always includes the core app and `OpenSPMouseFusion` add-in, and writes both Git commit IDs to `build-manifest.json`. To attach the same archive to a tagged, prerelease GitHub Release in this **private** repository:

```powershell
./tools/Publish-Personal.ps1 -Version 0.1.0 -Publish
```

The script checks GitHub visibility before packaging and again before publishing. It refuses dirty checkouts and any Fusion files tracked in the core repository. Never attach a personal archive to a release in `hummelm10/openSPMouse`; if that repository becomes public, its release assets become visible to its readers.

The add-in is installed through Autodesk Fusion's **Scripts and Add-Ins** dialog. Select the `FusionAddIn/OpenSPMouseFusion` directory from the extracted archive and run it manually while validating the first personal build. Startup is disabled in the manifest until live stability testing passes. See [Autodesk's add-in installation instructions](https://help.autodesk.com/view/fusion360/ENU/?caas=caas%2Fsfdcarticles%2Fsfdcarticles%2FHow-to-install-an-ADD-IN-and-Script-in-Fusion-360.html).

## Combined personal installer

After both repositories are committed and pushed, build a single private EXE with the .NET 10 SDK, GitHub CLI, and Inno Setup 6.3 or newer:

```powershell
.\tools\Build-PersonalInstaller.ps1 -Version 0.1.0
```

After validating the installer, publish the ZIP, EXE, and SHA-256 manifest together as a tagged prerelease **only in this private repository**:

```powershell
.\tools\Build-PersonalInstaller.ps1 -Version 0.1.0 -Publish
```

This calls the archive builder above, which refuses dirty or unpushed commits and confirms the Fusion repository is private. The installer includes the app, its .NET runtime, and only the tracked Fusion add-in files. It places the add-in in the existing Autodesk Fusion API add-in folder, or the modern default if neither known folder exists. A custom Fusion API folder still requires selecting the add-in in Fusion's dialog. The add-in remains set to manual startup. The installer and its SHA-256 sidecar manifest are written under ignored `artifacts/installer/` in this private repository; do not move them into the core repository.

The personal installer already contains the core desktop app; installing the separate core-only installer is unnecessary for this build.

The combined installer still uses the guided `MI_00` WinUSB step. It cannot offer a fully automatic LCD driver setup until the core project has a retail-appropriate signed, interface-specific driver package. See the core installer plan for that gate.
