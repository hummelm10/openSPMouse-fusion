# Install the Fusion add-in

OpenSPMouse has two separate Windows installers. The [core desktop installer](https://github.com/hummelm10/openSPMouse/releases/tag/v0.1.0-preview.15) supplies the SpacePilot input, LCD, profiles, and app. The [Fusion add-in installer](https://github.com/hummelm10/openSPMouse-fusion/releases/tag/fusion-v0.1.0-preview.5) supplies only the Fusion camera and command adapter. Both repositories and releases are private during the distribution review.

The current Fusion preview.5 was packaged with `matchingCoreVersion` set to preview.8. The core Fusion wire protocol and integration manager are unchanged through preview.15, and the installed preview.5 source files match the tagged add-in. A final physical check of **core preview.15 + Fusion preview.5** is still pending. The next Fusion prerelease, preview.6, will record the upcoming core preview.16 as its intended core version; neither new candidate has been published or physically paired yet.

## Install

1. Install the core desktop app first. The core installer sets up the SpacePilot LCD's `MI_00` interface without manual PowerShell typing. It also installs the editable Fusion profile, even if Fusion is absent.
2. Close Autodesk Fusion. Run the separate Fusion add-in installer from its private release. It uses the current user's Fusion AddIns folder and does not change the SpacePilot's USB drivers or core profiles.
3. Open Fusion. In **Utilities → Scripts and Add-Ins**, run **OpenSPMouseFusion** once. Its manifest requests automatic startup on later Fusion launches. Fusion may close this pane when you choose Run; check the connection status in OpenSPMouse.
4. Open a disposable design, select Fusion, and check **Fusion add-in connected** in OpenSPMouse. Test cap motion and one mapped view key before working on a saved design. Keep the old 3DxWare Fusion integration stopped to avoid duplicate navigation.

If you installed the add-in by copying files, move any old `OpenSPMouseFusion` folder out of both `%APPDATA%\Autodesk\Autodesk Fusion\API\AddIns\` and `%APPDATA%\Autodesk\Autodesk Fusion 360\API\AddIns\` before running its installer. The installer refuses an unmanaged duplicate rather than overwriting it. The manual [ZIP asset](https://github.com/hummelm10/openSPMouse-fusion/releases/tag/fusion-v0.1.0-preview.5) remains available for development and custom Fusion AddIns paths.

## Upgrade or remove

Close Fusion before upgrading or uninstalling the add-in. An upgrade through the same installer keeps its owned AddIns location; check the OpenSPMouse connection after reopening Fusion. The Fusion installer does not remove the core app, profiles, or LCD driver. Its uninstaller is listed as **OpenSPMouse Fusion Add-In** in Windows Installed apps and uses the project icon.

For a clean removal, uninstall the Fusion add-in, then uninstall the core app separately if desired. The core uninstaller offers its own exact `MI_00` LCD binding rollback and profile-retention choices. Removing only the Fusion add-in does not affect Fusion itself or other OpenSPMouse integrations. Do not install the local combined personal package over either separate installer; their file ownership overlaps.

## If it does not connect

| Symptom | Check |
| --- | --- |
| Add-in files missing or incomplete | Install the separate Fusion add-in, then reopen Fusion. A custom AddIns path is not detected by the desktop file check; a live connection still confirms it. |
| Files found, Fusion closed | Open Fusion; a disconnected warning is not shown just because Fusion is closed. |
| Fusion running, add-in disconnected | Enable or run OpenSPMouseFusion in Scripts and Add-Ins. Check its startup toggle if you want it to load automatically. |
| Scripts and Add-Ins pane closes on Run | Check whether OpenSPMouse reports a connection and Fusion stays responsive. Pane closure alone has occurred during successful starts. |
| View moves twice | Stop the old 3DxWare Fusion integration and confirm only OpenSPMouseFusion is active. |
| Setup refuses an AddIns folder | Back up and move the unmanaged duplicate outside both standard AddIns folders, then retry. |
| Setup cannot check whether Fusion is closed | The installer now stops before changing files. Close Fusion and retry; process-check launch or command failure is reported rather than ignored. |

The add-in listens only through the desktop app's loopback bridge at `127.0.0.1:39030`. Its startup request is in [OpenSPMouseFusion.manifest](../OpenSPMouseFusion/OpenSPMouseFusion.manifest). Tool commands return whether Fusion accepted the command, which does not prove a modeling operation was completed. The [core Fusion verification checklist](https://github.com/hummelm10/openSPMouse/blob/main/docs/fusion-verification.md) tracks the remaining physical page and endurance checks.

## License and development

The add-in's original source is [GPL-3.0-only](../LICENSE) with a [narrow Fusion linking exception](../FUSION-EXCEPTION.md); the exception permits combination with Fusion's runtime API but does not license Autodesk code or assets. The core app remains GPL-3.0-only. Project branding is original and [CC0-dedicated](../assets/branding/README.md). Public add-in distribution still needs review under the applicable [Autodesk terms](https://www.autodesk.com/company/terms-of-use/en/general-terms).

Developers can run the add-in's offline camera, context, and command tests with `python -m unittest discover -s tests -q` from the repo root. [RELEASE.md](../RELEASE.md) explains private build hashes, the separate installer, and local-only combined builds. The optional [toolbar catalog probe](../tools/FusionToolbarCatalog/README.md) records Fusion command IDs without executing those commands.
