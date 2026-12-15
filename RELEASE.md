# Private personal release

The private `hummelm10/openSPMouse-fusion` repository holds the Fusion add-in and the personal release asset. The core lives in the separate `hummelm10/openSPMouse` repository and can be public independently. The Fusion repository and every release containing its add-in must remain private. The core repository ignores this checkout as `fusion-private/`.

After committing and pushing both repositories, run from PowerShell:

```powershell
./tools/Publish-Personal.ps1 -Version 0.1.0
```

This builds a self-contained Windows x64 archive in ignored `artifacts/`. It always includes the core app and `OpenSPMouseFusion` add-in, and writes both Git commit IDs to `build-manifest.json`. The build command never publishes. It checks GitHub visibility, refuses dirty or unpushed checkouts, and refuses any Fusion files tracked in the core repository. Never attach a personal archive to a release in `hummelm10/openSPMouse`; if that repository becomes public, its release assets become visible to its readers.

The add-in is installed through Autodesk Fusion's **Scripts and Add-Ins** dialog. Select the `FusionAddIn/OpenSPMouseFusion` directory from the extracted archive and run it once. Its manifest requests automatic startup on later Fusion launches; verify this in Fusion's startup toggle. See [Autodesk's add-in installation instructions](https://help.autodesk.com/view/fusion360/ENU/?caas=caas%2Fsfdcarticles%2Fsfdcarticles%2FHow-to-install-an-ADD-IN-and-Script-in-Fusion-360.html).

## Combined personal installer

After both repositories are committed and pushed, build a single private EXE with the .NET 10 SDK, GitHub CLI, and Inno Setup 6.3 or newer:

```powershell
.\tools\Build-PersonalInstaller.ps1 -Version 0.1.0
```

This calls the archive builder above, which refuses dirty or unpushed commits and confirms the Fusion repository is private. The installer includes the app, its .NET runtime, and only the tracked Fusion add-in files. It places the add-in in the existing Autodesk Fusion API add-in folder, or the modern default if neither known folder exists. A custom Fusion API folder still requires selecting the add-in in Fusion's dialog. The add-in requests startup with Fusion after its first run. The installer and its SHA-256 sidecar manifest are written under ignored `artifacts/installer/` in this private repository; do not move them into the core repository.

The personal installer already contains the core desktop app; installing the separate core-only installer is unnecessary for this build.

## Publish the exact tested build

Install and test the personal EXE locally first. Record the **installer EXE** and ZIP SHA-256 values at that point, outside the build artifacts. The sidecar records both hashes and the exact core and Fusion commits; the ZIP contains its own `build-manifest.json`. Do not rebuild after testing.

Create and push `personal-v0.1.0` at the tested Fusion commit. The publish script requires this remote tag to exist and point to the manifest's Fusion commit; it never creates a tag automatically:

```powershell
git tag personal-v0.1.0
git push origin personal-v0.1.0
```

Enter the independently recorded hashes and run the read-only validation from this private repository:

```powershell
$testedInstallerSha256 = 'PASTE_THE_TESTED_INSTALLER_SHA256'
$testedArchiveSha256 = 'PASTE_THE_TESTED_ZIP_SHA256'
.\tools\Publish-ExistingPersonalRelease.ps1 -Version 0.1.0 `
    -ExpectedInstallerSha256 $testedInstallerSha256 `
    -ExpectedArchiveSha256 $testedArchiveSha256
```

After validation passes, use the same values to publish the **existing** ZIP, EXE, and sidecar as a tagged prerelease in this private repository:

```powershell
.\tools\Publish-ExistingPersonalRelease.ps1 -Version 0.1.0 `
    -ExpectedInstallerSha256 $testedInstallerSha256 `
    -ExpectedArchiveSha256 $testedArchiveSha256 -Publish
```

The script checks private repository visibility, the local Git origin, clean and pushed core/Fusion commits, the remote tag, ZIP build manifest, sidecar, and file hashes. Publication creates a private draft prerelease, uploads the three existing artifacts, compares GitHub's asset sizes and SHA-256 digests, then publishes the draft. A failed upload or digest check leaves the release as a draft for inspection; it never overwrites existing release assets.

The combined installer still uses the guided `MI_00` WinUSB step. It cannot offer a fully automatic LCD driver setup until the core project has a retail-appropriate signed, interface-specific driver package. See the core installer plan for that gate.
