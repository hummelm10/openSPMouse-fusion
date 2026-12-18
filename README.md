<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/branding/openspmouse-logo-dark.svg">
  <img src="assets/branding/openspmouse-logo-light.svg" alt="OpenSPMouse" width="600">
</picture>

# Fusion adapter

OpenSPMouseFusion is an independently developed Autodesk Fusion add-in for the SpacePilot Pro. The [core app](https://github.com/hummelm10/openSPMouse) reads the device and manages profiles and the LCD; this add-in applies six-axis motion and named commands inside Fusion. Both installers are currently private previews. This repository contains no Autodesk or 3Dconnexion SDK code or assets.

## Install and use

The currently published private installers are [core preview.15](https://github.com/hummelm10/openSPMouse/releases/tag/v0.1.0-preview.15) and [Fusion add-in preview.5](https://github.com/hummelm10/openSPMouse-fusion/releases/tag/fusion-v0.1.0-preview.5). The Fusion preview.5 manifest names core preview.8; the bridge protocol has not changed through core preview.15, but the final physical check of this installed pair remains pending. The next Fusion prerelease, preview.6, will record the upcoming core preview.16 explicitly. Neither new candidate has been published or physically paired yet. See the [installation, upgrade, uninstall, and troubleshooting guide](docs/INSTALL.md).

In Fusion, run **OpenSPMouseFusion** once from **Utilities → Scripts and Add-Ins**. Its manifest requests startup on later Fusion launches. OpenSPMouse reports when it connects. The add-in reconnects to the desktop's `127.0.0.1:39030` loopback bridge after an app restart. Keep the old 3DxWare Fusion integration stopped during testing to avoid duplicate navigation.

The base view keys request Fit, Home, Front/Back, Left/Right, Top/Bottom, Isometric, and clockwise/counterclockwise 90° roll. Numbered keys start the named Fusion tools selected in OpenSPMouse. Design tabs and contextual editing environments change the LCD function page; the desktop action picker shows friendly command names and editable tap/hold icons. A command result confirms that Fusion accepted a command, while the visible tool or model remains the check for its outcome.

## Development and license

Run offline tests with `python -m unittest discover -s tests -q`. The [private build guide](RELEASE.md) covers separate prerelease assets and local-only combined builds. The [optional toolbar catalog probe](tools/FusionToolbarCatalog/README.md) helps identify Fusion context and command IDs; it does not execute tools. For a contextual environment that is hard to inspect, the opt-in context probe is described in the [developer diagnostics](docs/DEVELOPMENT.md).

The source is [GPL-3.0-only](LICENSE) with the [narrow Fusion linking exception](FUSION-EXCEPTION.md); the core remains GPL-3.0-only. The original [branding](assets/branding/README.md) is dedicated under CC0 to the extent contributors hold rights. Public add-in distribution remains under review; the private release does not bundle Autodesk software, SDK code, or artwork.

