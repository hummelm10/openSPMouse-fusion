<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/branding/openspmouse-logo-dark.svg">
  <img src="assets/branding/openspmouse-logo-light.svg" alt="OpenSPMouse" width="600">
</picture>

# Fusion adapter

OpenSPMouseFusion is an independently developed Autodesk Fusion add-in for the SpacePilot Pro. The [core app](https://github.com/hummelm10/openSPMouse) reads the device and manages profiles and the LCD; this add-in applies six-axis motion and named commands inside Fusion. The add-in has its own installer and source repository. This repository contains no Autodesk or 3Dconnexion SDK code or assets.

## Install and use

The current prerelease pair is [core preview.16](https://github.com/hummelm10/openSPMouse/releases/tag/v0.1.0-preview.16) and [Fusion add-in preview.6](https://github.com/hummelm10/openSPMouse-fusion/releases/tag/fusion-v0.1.0-preview.6). The add-in's build manifest names core preview.16. The pair still needs its planned live installation and use checks; the published tags and hashes identify the exact packages to test. Older Fusion preview.5 named core preview.8 in its manifest. See the [installation, upgrade, uninstall, and troubleshooting guide](docs/INSTALL.md).

In Fusion, run **OpenSPMouseFusion** once from **Utilities → Scripts and Add-Ins**. Its manifest requests startup on later Fusion launches. OpenSPMouse reports when it connects. The add-in reconnects to the desktop's `127.0.0.1:39030` loopback bridge after an app restart. Keep the old 3DxWare Fusion integration stopped during testing to avoid duplicate navigation.

The base view keys request Fit, Home, Front/Back, Left/Right, Top/Bottom, Isometric, and clockwise/counterclockwise 90° roll. Numbered keys start the named Fusion tools selected in OpenSPMouse. Design tabs and contextual editing environments change the LCD function page; the desktop action picker shows friendly command names and editable tap/hold icons. A command result confirms that Fusion accepted a command, while the visible tool or model remains the check for its outcome.

## Development and license

Run offline tests with `python -m unittest discover -s tests -q`. The [release guide](RELEASE.md) covers separate prerelease assets and local-only combined builds. The [optional toolbar catalog probe](tools/FusionToolbarCatalog/README.md) helps identify Fusion context and command IDs; it does not execute tools. For a contextual environment that is hard to inspect, the opt-in context probe is described in the [developer diagnostics](docs/DEVELOPMENT.md).

The source is [GPL-3.0-only](LICENSE) with the [narrow Fusion linking exception](FUSION-EXCEPTION.md); the core remains GPL-3.0-only. The original [branding](assets/branding/README.md) is dedicated under CC0 to the extent contributors hold rights. OpenSPMouseFusion is independent of Autodesk and 3Dconnexion and does not bundle their software, SDK code, or artwork. The [source provenance](docs/PROVENANCE.md) distinguishes necessary public API references from copied development materials. Use of Fusion remains subject to [Autodesk's terms](https://www.autodesk.com/company/terms-of-use/en/general-terms).

