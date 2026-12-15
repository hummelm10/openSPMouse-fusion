# SPDX-License-Identifier: GPL-3.0-only WITH OpenSPMouse-Fusion-exception
"""Opt-in, read-only catalog of Fusion's public Design toolbar API.

This script is intentionally separate from the running navigation add-in. Run
it manually from Fusion's Scripts and Add-Ins dialog when a catalog is needed.
It never starts a modeling command or changes a document or UI control.
"""

import datetime
import json
import os
import traceback


DESIGN_WORKSPACE_ID = "FusionSolidEnvironment"
CATALOG_NAME = "fusion-toolbar-catalog.json"


def _read(value, property_name):
    # A toolbar can contain several control subclasses. Reading a property
    # that does not belong to a given subclass can raise in Fusion's wrapper.
    try:
        return getattr(value, property_name)
    except (AttributeError, RuntimeError):
        return None


def _definition(definition):
    if definition is None:
        return None
    return {
        "id": _read(definition, "id"),
        "name": _read(definition, "name"),
        "isNative": _read(definition, "isNative"),
    }


def _control(control, depth=0):
    kind = _read(control, "objectType") or type(control).__name__
    result = {
        "kind": str(kind).rsplit("::", 1)[-1],
        "id": _read(control, "id"),
        "index": _read(control, "index"),
        "isVisible": _read(control, "isVisible"),
    }
    command = _definition(_read(control, "commandDefinition"))
    if command is not None:
        result["command"] = command
    name = _read(control, "name") or (command or {}).get("name")
    if name is not None:
        result["name"] = name

    default = _definition(_read(control, "defaultCommandDefinition"))
    if default is not None:
        result["defaultCommand"] = default
    additional = _read(control, "additionalDefinitions")
    if additional is not None:
        result["additionalCommands"] = [_definition(item) for item in additional]

    children = _read(control, "controls")
    if children is not None and depth < 8:
        result["controls"] = [_control(item, depth + 1) for item in children]
    return result


def capture_design_toolbar(user_interface, captured_at_utc=None):
    """Return a serializable snapshot; call on Fusion's main thread only."""
    workspace = user_interface.workspaces.itemById(DESIGN_WORKSPACE_ID)
    if workspace is None:
        raise RuntimeError("Fusion's Design workspace is unavailable")
    active_workspace = _read(user_interface, "activeWorkspace")
    active_tab = _read(user_interface, "activeToolbarTab")
    in_design = _read(active_workspace, "id") == DESIGN_WORKSPACE_ID
    tabs = []
    for tab in workspace.toolbarTabs:
        panels = []
        for panel in tab.toolbarPanels:
            panels.append({
                "id": _read(panel, "id"),
                "name": _read(panel, "name"),
                "isVisible": _read(panel, "isVisible"),
                "controls": [_control(item) for item in panel.controls],
            })
        tabs.append({
            "id": _read(tab, "id"),
            "name": _read(tab, "name"),
            "isActive": _read(tab, "isActive"),
            "isVisible": _read(tab, "isVisible"),
            "panels": panels,
        })
    return {
        "schemaVersion": 1,
        "capturedAtUtc": captured_at_utc or datetime.datetime.now(
            datetime.timezone.utc).isoformat(),
        "source": "Autodesk Fusion public UserInterface API",
        "workspace": {"id": _read(workspace, "id"), "name": _read(workspace, "name")},
        "activeWorkspaceId": _read(active_workspace, "id"),
        "activeToolbarTabId": _read(active_tab, "id"),
        "activeTabId": _read(active_tab, "id") if in_design else None,
        "tabs": tabs,
    }


def write_design_toolbar_catalog(application, output_path=None):
    """Write the catalog only when explicitly called from a Fusion script."""
    if output_path is None:
        local_app_data = os.environ.get("LOCALAPPDATA")
        if not local_app_data:
            raise RuntimeError("LOCALAPPDATA is unavailable")
        output_path = os.path.join(local_app_data, "OpenSPMouse", CATALOG_NAME)
    output_path = os.fspath(output_path)
    payload = capture_design_toolbar(application.userInterface)
    active_edit_object = _read(application, "activeEditObject")
    payload["activeEditObjectType"] = _read(active_edit_object, "objectType")
    active_command = _read(application.userInterface, "activeCommand")
    payload["activeCommandId"] = _read(active_command, "id")
    directory = os.path.dirname(os.path.abspath(output_path))
    os.makedirs(directory, exist_ok=True)
    temporary_path = output_path + ".tmp"
    try:
        with open(temporary_path, "w", encoding="utf-8") as output:
            json.dump(payload, output, ensure_ascii=False, indent=2)
            output.write("\n")
        os.replace(temporary_path, output_path)
    finally:
        if os.path.exists(temporary_path):
            os.remove(temporary_path)
    return output_path


def run(context):
    """Fusion script entry point. No startup hook is registered."""
    import adsk.core

    try:
        application = adsk.core.Application.get()
        path = write_design_toolbar_catalog(application)
        application.log("OpenSPMouse toolbar catalog saved: " + path)
    except Exception:
        adsk.core.Application.log("OpenSPMouse toolbar catalog failed:\n" +
                                  traceback.format_exc())
