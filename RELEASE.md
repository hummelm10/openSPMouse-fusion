# Private personal release

The private `hummelm10/openSPMouse-fusion` repository holds the Fusion add-in and the personal release asset. The core lives in the separate `hummelm10/openSPMouse` repository. Both repositories must be private for the initial release. The core repository ignores this checkout as `fusion-private/`.

After committing and pushing both repositories, run from PowerShell:

```powershell
./tools/Publish-Personal.ps1 -Version 0.1.0
```

This builds a self-contained Windows x64 archive in ignored `artifacts/`. It always includes the core app and `OpenSPMouseFusion` add-in, and writes both Git commit IDs to `build-manifest.json`. To attach the same archive to a tagged, prerelease GitHub Release in this **private** repository:

```powershell
./tools/Publish-Personal.ps1 -Version 0.1.0 -Publish
```

The script checks GitHub visibility before packaging and again before publishing. It refuses dirty checkouts and any Fusion files tracked in the core repository. Never attach a personal archive to a release in `hummelm10/openSPMouse`; if that repository becomes public, its release assets become visible to its readers.

The add-in is installed through Autodesk Fusion's **Scripts and Add-Ins** dialog. Select the `FusionAddIn/OpenSPMouseFusion` directory from the extracted archive and enable **Run on Startup**. See [Autodesk's add-in installation instructions](https://help.autodesk.com/view/fusion360/ENU/?caas=caas%2Fsfdcarticles%2Fsfdcarticles%2FHow-to-install-an-ADD-IN-and-Script-in-Fusion-360.html).
