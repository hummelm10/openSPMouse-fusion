# Private personal release

The private `hummelm10/openSPMouse-fusion` repository holds the Fusion add-in and the personal release asset. The core lives in the separate `hummelm10/openSPMouse` repository and can be public independently. The Fusion repository and every release containing its add-in must remain private. The core repository ignores this checkout as `fusion-private/`.

For an archive without an installer, commit and push both repositories, then run from PowerShell:

```powershell
./tools/Publish-Personal.ps1 -Version 0.1.0-preview.1
```

This builds a self-contained Windows x64 archive in ignored `artifacts/`. It always includes the core app and `OpenSPMouseFusion` add-in, and writes both Git commit IDs to `build-manifest.json`. The build command never publishes. It checks GitHub visibility, refuses dirty or unpushed checkouts, and refuses any Fusion files tracked in the core repository. Never attach a personal archive to a release in `hummelm10/openSPMouse`; if that repository becomes public, its release assets become visible to its readers.

The add-in is installed through Autodesk Fusion's **Scripts and Add-Ins** dialog. Select the `FusionAddIn/OpenSPMouseFusion` directory from the extracted archive and run it once. Its manifest requests automatic startup on later Fusion launches; verify this in Fusion's startup toggle. See [Autodesk's add-in installation instructions](https://help.autodesk.com/view/fusion360/ENU/?caas=caas%2Fsfdcarticles%2Fsfdcarticles%2FHow-to-install-an-ADD-IN-and-Script-in-Fusion-360.html).

## Combined personal installer

For the combined preview, commit and push both repositories, then run only the combined builder. It creates the archive itself and refuses to overwrite an archive or installer of the same version. The build needs the .NET 10 SDK, GitHub CLI, and Inno Setup 6.3 or newer:

```powershell
.\tools\Build-PersonalInstaller.ps1 -Version 0.1.0-preview.1
```

This calls the archive builder above, which refuses dirty or unpushed commits and confirms the Fusion repository is private. The installer includes the app, its .NET runtime, and only the tracked Fusion add-in files. It places the add-in in the existing Autodesk Fusion API add-in folder, or the modern default if neither known folder exists. A custom Fusion API folder still requires selecting the add-in in Fusion's dialog. The add-in requests startup with Fusion after its first run. The installer and its SHA-256 sidecar manifest are written under ignored `artifacts/installer/` in this private repository; do not move them into the core repository.

The personal installer already contains the core desktop app; installing the separate core-only installer is unnecessary for this build.

## Publish the exact preview build

Inspect the personal EXE and ZIP and record their SHA-256 values outside the build artifacts. The sidecar records both hashes and the exact core and Fusion commits; the ZIP contains its own `build-manifest.json`. Keep these exact files for the planned clean-install and rollback tests. This private preview is published before those tests; it is not the accepted v1 release. Do not rebuild the preview after recording its hashes.

Create and push `personal-v0.1.0-preview.1` at the packaged Fusion commit. The publish script requires this remote tag to exist and point to the manifest's Fusion commit; it never creates a tag automatically:

```powershell
git tag personal-v0.1.0-preview.1
git push origin personal-v0.1.0-preview.1
```

Enter the independently recorded hashes and run the read-only validation from this private repository:

```powershell
$previewInstallerSha256 = 'PASTE_THE_PREVIEW_INSTALLER_SHA256'
$previewArchiveSha256 = 'PASTE_THE_PREVIEW_ZIP_SHA256'
.\tools\Publish-ExistingPersonalRelease.ps1 -Version 0.1.0-preview.1 `
    -ExpectedInstallerSha256 $previewInstallerSha256 `
    -ExpectedArchiveSha256 $previewArchiveSha256
```

After validation passes, use the same values to publish the **existing** ZIP, EXE, and sidecar as a tagged prerelease in this private repository:

```powershell
.\tools\Publish-ExistingPersonalRelease.ps1 -Version 0.1.0-preview.1 `
    -ExpectedInstallerSha256 $previewInstallerSha256 `
    -ExpectedArchiveSha256 $previewArchiveSha256 -Publish
```

The script checks private repository visibility, the local Git origin, clean and pushed core/Fusion commits, the remote tag, ZIP build manifest, sidecar, and file hashes. Publication creates a private draft prerelease, uploads the three existing artifacts, compares GitHub's asset sizes and SHA-256 digests, then publishes the draft. A failed upload or digest check leaves the release as a draft for inspection; it never overwrites existing release assets.

The combined installer bundles the verified, Akeo-signed Zadig 2.9 utility, its matching GPL source archive, and a helper that checks the exact `MI_00` child and Microsoft HID on `MI_01`. The user must still select `MI_00` in Zadig and approve its administrator prompt; Zadig generates a locally signed package and adds its certificate to Windows trust stores. The uninstaller offers a narrowly checked `MI_00` package removal path and a profile retention choice. It cannot offer fully automatic LCD driver setup until a retail-appropriate signed, interface-specific package passes clean-machine tests. Windows 10 and clean-machine installer validation are pending.

## Fusion-only installer and prerelease

This second installer contains the Fusion add-in, its license, and a build manifest. It does not install the OpenSPMouse desktop app or change USB drivers. Uninstall the combined personal package before installing the Fusion-only package, or uninstall the Fusion-only package before installing the combined one; both manage the same add-in folder. Close Fusion before installation and reopen it afterward. [Autodesk documents the per-user add-in directory](https://help.autodesk.com/view/fusion360/ENU/?caas=caas%2Fsfdcarticles%2Fsfdcarticles%2FHow-to-install-an-ADD-IN-and-Script-in-Fusion-360.html).

After committing and pushing this private repository, build the add-in installer and manual ZIP:

```powershell
.\tools\Build-FusionInstaller.ps1 -Version 0.1.0-preview.1
```

The builder refuses a public Fusion repository, an unexpected Git origin, a dirty checkout, or a commit not pushed to `origin/main`. It stages only Git-tracked add-in source files, records the Fusion commit and matching desktop version, and writes EXE/ZIP hashes to an ignored sidecar. Inspect the EXE and ZIP, record their hashes, and keep the exact files for the planned clean-install and uninstall test.

Tag the packaged Fusion commit and push the tag:

```powershell
git tag fusion-v0.1.0-preview.1
git push origin fusion-v0.1.0-preview.1
```

Then validate and publish the exact installer, ZIP, and sidecar as a **private prerelease**:

```powershell
$installerHash = (Get-FileHash artifacts\installer\OpenSPMouseFusion-0.1.0-preview.1-win-x64.exe -Algorithm SHA256).Hash
$archiveHash = (Get-FileHash artifacts\OpenSPMouseFusion-0.1.0-preview.1-win-x64.zip -Algorithm SHA256).Hash
.\tools\Publish-FusionRelease.ps1 -Version 0.1.0-preview.1 `
    -ExpectedInstallerSha256 $installerHash -ExpectedArchiveSha256 $archiveHash
.\tools\Publish-FusionRelease.ps1 -Version 0.1.0-preview.1 `
    -ExpectedInstallerSha256 $installerHash -ExpectedArchiveSha256 $archiveHash -Publish
```

The publisher rechecks the private repository, pushed commit and tag, source and artifact manifests, hashes, and uploaded asset digests. It creates a draft first and publishes only after all three assets match. A prerelease made before clean-install testing must state that the installation and rollback checks are pending.
