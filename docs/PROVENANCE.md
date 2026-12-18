# Fusion add-in source provenance

OpenSPMouseFusion is an original Python add-in. Its source calls Fusion's public
`adsk.core` and `adsk.fusion` interfaces to update the camera, read the active
workspace, and start selected commands. The workspace, tab, and command IDs in
`OpenSPMouseFusion.py` were read through Fusion's public user-interface API.
Autodesk's [user-interface guide](https://help.autodesk.com/cloudhelp/ENU/Fusion-360-API/files/UserInterface_UM.htm)
describes these IDs, and its [UI-to-file sample](https://help.autodesk.com/cloudhelp/ENU/Fusion-360-API/files/WriteUserInterfaceToFile_Sample.htm)
shows how to enumerate them. The optional `FusionToolbarCatalog` script uses
that public interface and writes its results to ignored local app data.

The tracked source and the preview.6 add-in package contain no copied Autodesk
SDK libraries, stubs, scripts, sample code, documentation, artwork, or captured
catalogs. The release ZIP contains the add-in's original Python files and
manifest, the GPL license and linking exception, setup text, and a build
manifest. The standalone installer adds the original OpenSPMouse icon. Its
[builder](../tools/Build-FusionInstaller.ps1) stages only tracked files from
`OpenSPMouseFusion/` and the named license and setup files.

The source necessarily contains public API names and command IDs: removing
those references would prevent the add-in from working. This inventory
distinguishes those interface references from copies of Autodesk development
materials. It does not grant rights in Autodesk software or settle the
interpretation of [Autodesk's terms](https://www.autodesk.com/company/terms-of-use/en/general-terms).
The [GPL linking exception](../FUSION-EXCEPTION.md) applies to this project's
code only.
