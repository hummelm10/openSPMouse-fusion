# SPDX-License-Identifier: GPL-3.0-only WITH OpenSPMouse-Fusion-exception
"""The optional toolbar probe reads IDs without executing Fusion commands."""

import importlib.util
import json
import pathlib
import tempfile
import types
import unittest


SOURCE = (pathlib.Path(__file__).resolve().parents[1] / "tools" /
          "FusionToolbarCatalog" / "FusionToolbarCatalog.py")
SPEC = importlib.util.spec_from_file_location("fusion_toolbar_catalog_test", SOURCE)
CATALOG = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CATALOG)


def value(**properties):
    return types.SimpleNamespace(**properties)


class Workspaces:
    def __init__(self, design):
        self.design = design

    def itemById(self, identifier):
        return self.design if identifier == "FusionSolidEnvironment" else None


def fake_fusion_ui():
    extrude = value(id="ExtrudeCommand", name="Extrude", isNative=True)
    revolve = value(id="RevolveCommand", name="Revolve", isNative=True)
    command = value(objectType="adsk::core::CommandControl", id="ExtrudeCommand",
                    index=0, isVisible=True, commandDefinition=extrude)
    split = value(objectType="adsk::core::SplitButtonControl", id="CreateGroup",
                  index=1, isVisible=True, defaultCommandDefinition=extrude,
                  additionalDefinitions=[revolve])
    dropdown = value(objectType="adsk::core::DropDownControl", id="CreateDropdown",
                     index=2, isVisible=True, name="Create",
                     controls=[command, split])
    panel = value(id="SolidCreatePanel", name="Create", isVisible=True,
                  controls=[dropdown])
    solid = value(id="SolidTab", name="SOLID", isActive=True,
                  isVisible=True, toolbarPanels=[panel])
    mesh = value(id="MeshEnvironmentTab", name="MESH", isActive=False,
                 isVisible=True, toolbarPanels=[])
    design = value(id="FusionSolidEnvironment", name="Design",
                   toolbarTabs=[solid, mesh])
    ui = value(workspaces=Workspaces(design), activeWorkspace=design,
               activeToolbarTab=solid)
    return ui


class ToolbarCatalogTests(unittest.TestCase):
    def test_nested_control_and_split_button_command_ids_are_captured(self):
        result = CATALOG.capture_design_toolbar(fake_fusion_ui(), "test-time")

        self.assertEqual(result["activeTabId"], "SolidTab")
        self.assertEqual(result["activeWorkspaceId"], "FusionSolidEnvironment")
        self.assertEqual(result["activeToolbarTabId"], "SolidTab")
        self.assertEqual([tab["id"] for tab in result["tabs"]],
                         ["SolidTab", "MeshEnvironmentTab"])
        dropdown = result["tabs"][0]["panels"][0]["controls"][0]
        self.assertEqual(dropdown["id"], "CreateDropdown")
        self.assertEqual(dropdown["controls"][0]["command"]["id"], "ExtrudeCommand")
        self.assertEqual(dropdown["controls"][0]["name"], "Extrude")
        self.assertEqual(dropdown["controls"][1]["defaultCommand"]["id"],
                         "ExtrudeCommand")
        self.assertEqual(dropdown["controls"][1]["additionalCommands"][0]["id"],
                         "RevolveCommand")

    def test_unknown_active_tab_falls_back_without_mutating_ui(self):
        ui = fake_fusion_ui()
        ui.activeToolbarTab = None
        ui.activeWorkspace = value(id="OtherEnvironment")
        ui.activeToolbarTab = value(id="FormTab")

        result = CATALOG.capture_design_toolbar(ui, "test-time")

        self.assertIsNone(result["activeTabId"])
        self.assertEqual(result["activeWorkspaceId"], "OtherEnvironment")
        self.assertEqual(result["activeToolbarTabId"], "FormTab")
        self.assertEqual(result["tabs"][0]["id"], "SolidTab")

    def test_explicit_write_produces_json_and_no_fusion_command_runs(self):
        application = value(userInterface=fake_fusion_ui(),
                            activeEditObject=value(objectType="adsk::fusion::FormFeature"))
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "catalog.json"
            returned = CATALOG.write_design_toolbar_catalog(application, path)

            self.assertEqual(returned, str(path))
            written = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(written["tabs"][0]["id"], "SolidTab")
            self.assertEqual(written["activeEditObjectType"], "adsk::fusion::FormFeature")
            self.assertFalse(path.with_suffix(".json.tmp").exists())

    def test_design_workspace_is_required(self):
        ui = fake_fusion_ui()
        ui.workspaces = Workspaces(None)
        with self.assertRaisesRegex(RuntimeError, "Design workspace"):
            CATALOG.capture_design_toolbar(ui)


if __name__ == "__main__":
    unittest.main()
