# Fusion toolbar catalog probe

This optional Fusion **script** reads the public Design workspace toolbar API and
writes tab, panel, nested control, and command-definition IDs and names to
`%LOCALAPPDATA%\OpenSPMouse\fusion-toolbar-catalog.json`. It does not run any
commands, alter a design, or change the running OpenSPMouse add-in.

To use it, add this folder as a script in Fusion's **Scripts and Add-Ins** dialog
and select **Run**. The script is disabled at startup. Its output can be used to
select stable, language-independent tab and command IDs for editable starter
profiles. UI labels are included for review and may be localized.
