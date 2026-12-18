# Develop the Fusion adapter

The [core desktop app](https://github.com/hummelm10/openSPMouse) owns SpacePilot HID input, motion profiles, buttons, and the LCD. This repository owns the original Fusion Python add-in. The two processes communicate through a loopback TCP connection on `127.0.0.1:39030`; the add-in sends a hello message, reports its active Fusion context, and receives normalized motion and named view/tool requests. Each command result reports started, unavailable, or error. The core does not load Autodesk API libraries.

`OpenSPMouseFusion/OpenSPMouseFusion.py` contains the Fusion event adapter and an allowlist of tool IDs. `camera_math.py` holds the camera math without a Fusion dependency. The add-in queues camera work on Fusion's main thread and limits redraws so the UI remains responsive. Its manifest requests startup when Fusion launches, and the connection loop reconnects if the desktop app restarts.

## Test changes

From this repository's root, run:

```powershell
python -m unittest discover -s tests -q
```

The offline tests cover camera behavior, context and tool mapping, the Fusion installer process guard, and standalone release visibility checks. The release tests exercise the actual PowerShell guards with mocked PUBLIC, PRIVATE, unknown, and failed visibility responses; they do not build or publish artifacts. These tests do not prove that Fusion starts a command in a live workspace. For a live check, use a disposable Fusion document and the [core verification checklist](https://github.com/hummelm10/openSPMouse/blob/main/docs/fusion-verification.md). Test cap motion, LCD page, tap and hold, view changes, add-in reconnect, and a sustained responsive session with the intended installed core/Fusion version pair. Record the two commits and installer hashes.

The repository's [Windows CI workflow](../.github/workflows/test.yml) runs the same offline test command on pushes and pull requests. It does not install Fusion, launch an installer, access the SpacePilot, or publish a release. A green run is a source check; the live acceptance checks above still apply.

## Context diagnostics

Use [FusionToolbarCatalog](../tools/FusionToolbarCatalog/README.md) to list available toolbar/workspace IDs without executing tools. For a contextual environment such as Form, create an empty `%LOCALAPPDATA%\OpenSPMouse\enable-fusion-context-probe` file before reloading the add-in. It then writes only workspace, toolbar, edit-object, and command IDs plus Form-tab visibility flags to `%LOCALAPPDATA%\OpenSPMouse\fusion-context-probe.json`. It keeps at most 64 state changes and writes them off Fusion's main thread. Remove the marker and reload the add-in to turn the probe off. The diagnostic is off by default.

## Package boundaries

Keep the Fusion add-in and its installer in this repository. The core repository ignores its `fusion-private/` checkout. Commit source separately in both repositories; see [RELEASE.md](../RELEASE.md) for build and hash checks. The separate Fusion installer contains the add-in, its manifest, GPL license, linking exception, and project icon. A combined personal installer is a local test artifact and must stay out of GitHub Releases.

Use original code and artwork. Do not copy Autodesk or 3Dconnexion SDK code, files, or artwork into the project. This add-in uses [GPL-3.0-only](../LICENSE) with a [narrow Fusion linking exception](../FUSION-EXCEPTION.md); the core is GPL-3.0-only. The add-in is independent of Autodesk and 3Dconnexion. The standalone release scripts accept the expected repository in either PUBLIC or PRIVATE visibility; the combined personal build remains local-only and requires a private checkout.
