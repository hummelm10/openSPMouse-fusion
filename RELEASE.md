# Fusion releases and local combined builds

The `hummelm10/openSPMouse-fusion` repository holds the Fusion add-in and local combined build tooling. The core lives in the separate `hummelm10/openSPMouse` repository. The standalone Fusion add-in may be published as a prerelease while this repository is public or private. **Keep combined desktop-and-Fusion installers and ZIPs local; never attach them to GitHub Releases.** The core repository ignores this checkout as `fusion-private/`.

End-user steps are in the [Fusion installation guide](docs/INSTALL.md). The published Fusion preview.6 manifest names core preview.16; the planned live paired installation check is still pending. Fusion preview.5 historically named core preview.8. Published artifacts stay attached to their original tags and source commits. New source or release-tool changes require a new versioned build, rather than replacing a published package.

The legacy combined build tools require this repository to remain private. If it is public, use the two standalone installers instead. While it is private, an archive without an installer can be built after committing and pushing both repositories:

```powershell
./tools/Publish-Personal.ps1 -Version 0.1.0-preview.1
```

Despite its historical name, `Publish-Personal.ps1` only builds a self-contained Windows x64 archive in ignored `artifacts/`; it never publishes. It includes the core app and `OpenSPMouseFusion` add-in and writes both Git commit IDs to `build-manifest.json`. It checks GitHub visibility, refuses dirty or unpushed checkouts, and refuses any Fusion files tracked in the core repository. Keep this archive local and out of both repositories' releases.

The add-in is installed through Autodesk Fusion's **Scripts and Add-Ins** dialog. Select the `FusionAddIn/OpenSPMouseFusion` directory from the extracted archive and run it once. Its manifest requests automatic startup on later Fusion launches; verify this in Fusion's startup toggle. See [Autodesk's add-in installation instructions](https://help.autodesk.com/view/fusion360/ENU/?caas=caas%2Fsfdcarticles%2Fsfdcarticles%2FHow-to-install-an-ADD-IN-and-Script-in-Fusion-360.html).

## Local combined personal installer

For a local combined preview while this repository is private, commit and push both repositories, then run only the combined builder. It creates the archive itself and refuses to overwrite an archive or installer of the same version. The build needs the .NET 10 SDK, GitHub CLI, and Inno Setup 6.3 or newer:

```powershell
.\tools\Build-PersonalInstaller.ps1 -Version 0.1.0-preview.1
```

This calls the archive builder above, which refuses dirty or unpushed commits and confirms the Fusion repository is private. The installer includes the app, its .NET runtime, and only the tracked Fusion add-in files. It places the add-in in the existing Autodesk Fusion API add-in folder, or the modern default if neither known folder exists. A custom Fusion API folder still requires selecting the add-in in Fusion's dialog. The add-in requests startup with Fusion after its first run. The installer and its SHA-256 sidecar manifest are written under ignored `artifacts/installer/` in this checkout; do not move them into the core repository.

The personal installer already contains the core desktop app; installing the separate core-only installer is unnecessary for this build.

## Validate the local combined build

Inspect the personal EXE and ZIP and record their SHA-256 values outside the build artifacts. The sidecar records both hashes and the exact core and Fusion commits; the ZIP contains its own `build-manifest.json`. Keep these exact local files for clean-install and rollback tests. Do not rebuild the preview after recording its hashes. While the repository is private, enter the independently recorded hashes and run the read-only validation:

```powershell
$previewInstallerSha256 = 'PASTE_THE_PREVIEW_INSTALLER_SHA256'
$previewArchiveSha256 = 'PASTE_THE_PREVIEW_ZIP_SHA256'
.\tools\Publish-ExistingPersonalRelease.ps1 -Version 0.1.0-preview.1 `
    -ExpectedInstallerSha256 $previewInstallerSha256 `
    -ExpectedArchiveSha256 $previewArchiveSha256
```

The validator checks private repository visibility, Git origins, clean and pushed core/Fusion commits, the ZIP build manifest, sidecar, and file hashes. Its legacy `-Publish` switch now fails immediately with a local-only message. Do not create a `personal-v*` release or upload combined artifacts manually.

The local-only combined installer still bundles the verified, Akeo-signed Zadig 2.9 utility, its matching GPL source archive, and a guided `MI_00` helper. It has not adopted the standalone core installer's one-step inbox WinUSB binding flow and must not be offered as an end-user release. The user must select `MI_00` in Zadig for this older local workflow; `MI_01` remains Microsoft HID. The combined uninstaller offers a narrowly checked `MI_00` rollback and a profile retention choice. Windows 10 and clean-machine validation remain pending.

## Fusion-only installer and prerelease

This second installer contains the Fusion add-in, its license, and a build manifest. It does not install the OpenSPMouse desktop app or change USB drivers. Uninstall the combined personal package before installing the Fusion-only package, or uninstall the Fusion-only package before installing the combined one; both manage the same add-in folder. Close Fusion before installation and reopen it afterward. [Autodesk documents the per-user add-in directory](https://help.autodesk.com/view/fusion360/ENU/?caas=caas%2Fsfdcarticles%2Fsfdcarticles%2FHow-to-install-an-ADD-IN-and-Script-in-Fusion-360.html).

After committing and pushing the repository, build a **new** add-in installer and manual ZIP. The following example uses hypothetical Fusion preview.7 with core preview.16; choose the actual version pair for the next release. Fusion preview.6 was already built and published from its tagged commit, so do not rerun its build command or overwrite its artifacts:

```powershell
.\tools\Build-FusionInstaller.ps1 -Version 0.1.0-preview.7 -CoreVersion 0.1.0-preview.16
```

The builder accepts only the expected Git origin with confirmed PUBLIC or PRIVATE visibility, a clean checkout, and a commit pushed to `origin/main`. It stages only Git-tracked add-in source files, records the Fusion commit and the explicitly supplied matching desktop version, and writes EXE/ZIP hashes to an ignored sidecar. If `-CoreVersion` is omitted for an older same-version pair, it defaults to the Fusion version. Inspect the EXE and ZIP, record their hashes, and keep the exact files for the planned clean-install and uninstall test. The EXE uses the project icon for setup, uninstall, and Windows Programs and Features.

After the build and review, tag that exact packaged Fusion commit and push the tag:

```powershell
git tag fusion-v0.1.0-preview.7
git push origin fusion-v0.1.0-preview.7
```

Then validate and publish the exact installer, ZIP, and sidecar as a prerelease:

```powershell
$installerHash = (Get-FileHash artifacts\installer\OpenSPMouseFusion-0.1.0-preview.7-win-x64.exe -Algorithm SHA256).Hash
$archiveHash = (Get-FileHash artifacts\OpenSPMouseFusion-0.1.0-preview.7-win-x64.zip -Algorithm SHA256).Hash
.\tools\Publish-FusionRelease.ps1 -Version 0.1.0-preview.7 `
    -ExpectedInstallerSha256 $installerHash -ExpectedArchiveSha256 $archiveHash
.\tools\Publish-FusionRelease.ps1 -Version 0.1.0-preview.7 `
    -ExpectedInstallerSha256 $installerHash -ExpectedArchiveSha256 $archiveHash `
    -InstallVerificationStatus Pending -Publish
```

The publisher rechecks the expected repository's PUBLIC or PRIVATE visibility, pushed commit and tag, source and artifact manifests, hashes, and uploaded asset digests. It creates a draft first and publishes only after all three assets match. Release notes must state the actual installation and rollback test status.

Both Fusion installers call a hidden Windows PowerShell process probe before changing add-in files. Exit 0 means Fusion is closed; exit 9 means it is running; any other result, including a failure to launch the probe, stops setup or uninstall with a visible error. This guard requires no user typing. The separate installer never modifies core profiles, HID, or LCD bindings.
