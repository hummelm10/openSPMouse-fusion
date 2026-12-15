# SPDX-License-Identifier: GPL-3.0-only WITH OpenSPMouse-Fusion-exception
"""Check camera assignment ordering against the documented Fusion API behavior."""

import copy
import importlib.util
import json
import pathlib
import sys
import tempfile
import types
import unittest
from unittest.mock import Mock, patch


def point(x, y, z):
    return types.SimpleNamespace(x=x, y=y, z=z)


class FakeCamera:
    def __init__(self, camera_type):
        self.cameraType = camera_type
        self._orientation = 3  # FrontViewOrientation
        self.orientation_set_count = 0
        self.eye = point(0.0, -10.0, 0.0)
        self.target = point(0.0, 0.0, 0.0)
        self.upVector = point(0.0, 0.0, 1.0)
        self.extents = (20.0, 10.0)
        self.perspectiveAngle = 0.73
        self.isFitView = False
        self.isSmoothTransition = False

    @property
    def viewOrientation(self):
        return self._orientation

    @viewOrientation.setter
    def viewOrientation(self, value):
        self.orientation_set_count += 1
        self._orientation = value
        # The documented setter resets camera values except cameraType.
        directions = {
            3: (0.0, -10.0, 0.0),
            4: (0.0, 0.0, 10.0),
            8: (10.0, -10.0, 10.0),
        }
        self.eye = point(*directions.get(value, (0.0, -10.0, 0.0)))
        self.target = point(0.0, 0.0, 0.0)
        self.upVector = point(0.0, 0.0, 1.0)
        self.extents = (10.0, 10.0)
        self.perspectiveAngle = 0.55

    def getExtents(self):
        return True, *self.extents

    def setExtents(self, width, height):
        self.extents = (width, height)
        return True


class FakeViewport:
    def __init__(self, camera):
        self._camera = camera
        self.assignment_count = 0
        self.refresh_count = 0
        self.frontEyeDirection = point(0.0, 1.0, 0.0)
        self.frontUpDirection = point(0.0, 0.0, 1.0)

    @property
    def camera(self):
        return copy.deepcopy(self._camera)

    @camera.setter
    def camera(self, value):
        self.assignment_count += 1
        self._camera = copy.deepcopy(value)

    def refresh(self):
        self.refresh_count += 1
        if self._camera.viewOrientation == 3:
            self._camera.eye = point(0.0, -10.0, 0.0)


class StopAfterWaits:
    def __init__(self, count):
        self.remaining = count

    def is_set(self):
        return self.remaining <= 0

    def wait(self, _seconds):
        self.remaining -= 1


def load_adapter():
    core = types.ModuleType("adsk.core")
    core.CustomEventHandler = object
    core.Point3D = types.SimpleNamespace(create=point)
    core.Vector3D = types.SimpleNamespace(create=point)
    core.CameraTypes = types.SimpleNamespace(OrthographicCameraType=0)
    core.ViewOrientations = types.SimpleNamespace(
        ArbitraryViewOrientation=0, FrontViewOrientation=3,
        TopViewOrientation=4, IsoTopRightViewOrientation=8)
    core.Application = types.SimpleNamespace(log=lambda _: None)
    fusion = types.ModuleType("adsk.fusion")
    fusion.Sketch = types.SimpleNamespace(classType=lambda: "adsk::fusion::Sketch")
    adsk = types.ModuleType("adsk")
    adsk.core = core
    adsk.fusion = fusion
    source = (pathlib.Path(__file__).resolve().parents[1] /
              "OpenSPMouseFusion" / "OpenSPMouseFusion.py")
    spec = importlib.util.spec_from_file_location("openspmouse_fusion_test", source)
    module = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, {"adsk": adsk, "adsk.core": core,
                                  "adsk.fusion": fusion}):
        spec.loader.exec_module(module)
    return module


class CameraAdapterTests(unittest.TestCase):
    def test_opt_in_context_probe_records_only_changed_ui_ids(self):
        adapter = load_adapter()
        with tempfile.TemporaryDirectory() as temporary:
            directory = pathlib.Path(temporary) / "OpenSPMouse"
            directory.mkdir()
            form_tab = types.SimpleNamespace(id="FormTab", isActive=False,
                                             isVisible=False)
            design = types.SimpleNamespace(toolbarTabs=types.SimpleNamespace(
                itemById=lambda identifier: form_tab if identifier == "FormTab" else None))
            ui = types.SimpleNamespace(
                activeWorkspace=types.SimpleNamespace(id="FusionSolidEnvironment"),
                activeToolbarTab=types.SimpleNamespace(id="ToolsTab"),
                activeCommand=None,
                workspaces=types.SimpleNamespace(itemById=lambda identifier: design))
            adapter._app = types.SimpleNamespace(
                userInterface=ui,
                activeEditObject=types.SimpleNamespace(objectType="adsk::fusion::Component"))
            with patch.dict(adapter.os.environ, {"LOCALAPPDATA": temporary}):
                adapter._sample_context_probe()
                self.assertTrue(adapter._context_probe_updates.empty())
                (directory / "enable-fusion-context-probe").touch()
                adapter._context_probe_enabled = True
                adapter._sample_context_probe()
                adapter._sample_context_probe()
                ui.activeWorkspace.id = "FusionSculptEnvironment"
                ui.activeToolbarTab = None
                ui.activeCommand = types.SimpleNamespace(id="SculptEditForm")
                adapter._app.activeEditObject.objectType = "adsk::fusion::FormFeature"
                form_tab.isActive = True
                form_tab.isVisible = True
                adapter._sample_context_probe()

                first = adapter._context_probe_updates.get_nowait()
                second = adapter._context_probe_updates.get_nowait()
                self.assertTrue(adapter._context_probe_updates.empty())
                adapter._write_context_probe_record(first)
                adapter._write_context_probe_record(second)
                saved = json.loads((directory / "fusion-context-probe.json").read_text(
                    encoding="utf-8"))
                self.assertEqual(saved["schemaVersion"], 1)
                self.assertEqual(saved["records"], [first, second])
                self.assertEqual(second, {
                    "activeWorkspaceId": "FusionSculptEnvironment",
                    "activeToolbarTabId": None,
                    "activeEditObjectType": "adsk::fusion::FormFeature",
                    "activeCommandId": "SculptEditForm",
                    "formTabIsActive": True,
                    "formTabIsVisible": True,
                })

    def test_context_probe_history_is_bounded(self):
        adapter = load_adapter()
        with tempfile.TemporaryDirectory() as temporary:
            with patch.dict(adapter.os.environ, {"LOCALAPPDATA": temporary}):
                for index in range(70):
                    adapter._write_context_probe_record({"activeToolbarTabId": str(index)})
                path = pathlib.Path(temporary) / "OpenSPMouse" / "fusion-context-probe.json"
                saved = json.loads(path.read_text(encoding="utf-8"))["records"]
                self.assertEqual(len(saved), adapter._MAX_CONTEXT_PROBE_RECORDS)
                self.assertEqual(saved[0]["activeToolbarTabId"], "6")
                self.assertEqual(saved[-1]["activeToolbarTabId"], "69")

    def test_connection_sends_initial_context_from_main_thread_probe(self):
        adapter = load_adapter()
        adapter._stop = StopAfterWaits(1)
        handler = adapter._MotionHandler()
        adapter._app = types.SimpleNamespace(
            activeEditObject=types.SimpleNamespace(objectType="adsk::fusion::Sketch"),
            fireCustomEvent=lambda _event_id, payload: handler.notify(
                types.SimpleNamespace(additionalInfo=payload)))

        class Connection:
            def __init__(self):
                self.sent = []
                self.reads = 0

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return None

            def settimeout(self, _seconds):
                pass

            def sendall(self, payload):
                self.sent.append(payload)

            def recv(self, _size):
                self.reads += 1
                if self.reads == 1:
                    raise adapter.socket.timeout()
                return b""

        connection = Connection()
        with patch.object(adapter.socket, "create_connection",
                          return_value=connection):
            adapter._connection_loop()

        self.assertIn(b'{"t":"hello","app":"openspmouse-fusion"}\n', connection.sent)
        self.assertIn(b'{"t":"context","value":"fusion.sketch"}\n', connection.sent)

    def test_context_probe_reports_sketch_entry_and_exit_only_once(self):
        adapter = load_adapter()
        adapter._socket = object()
        adapter._app = types.SimpleNamespace(activeEditObject=None)
        handler = adapter._MotionHandler()

        with patch.object(adapter.time, "monotonic", side_effect=[0.0, 0.3, 0.6, 0.9]):
            handler.notify(types.SimpleNamespace(additionalInfo='{"t":"context_probe"}'))
            self.assertEqual(adapter._context_updates.get_nowait(), "fusion.design")

            handler.notify(types.SimpleNamespace(additionalInfo='{"t":"context_probe"}'))
            self.assertTrue(adapter._context_updates.empty())

            adapter._app.activeEditObject = types.SimpleNamespace(
                objectType="adsk::fusion::Sketch")
            handler.notify(types.SimpleNamespace(additionalInfo='{"t":"context_probe"}'))
            self.assertEqual(adapter._context_updates.get_nowait(), "fusion.sketch")

            adapter._app.activeEditObject = types.SimpleNamespace(
                objectType="adsk::fusion::Component")
            handler.notify(types.SimpleNamespace(additionalInfo='{"t":"context_probe"}'))
            self.assertEqual(adapter._context_updates.get_nowait(), "fusion.design")

    def test_context_sampling_is_rate_limited(self):
        adapter = load_adapter()
        adapter._socket = object()
        adapter._app = types.SimpleNamespace(activeEditObject=None)
        handler = adapter._MotionHandler()
        probe = types.SimpleNamespace(additionalInfo='{"t":"context_probe"}')

        with patch.object(adapter.time, "monotonic", side_effect=[1.0, 1.1, 1.26]):
            handler.notify(probe)
            self.assertEqual(adapter._context_updates.get_nowait(), "fusion.design")
            adapter._app.activeEditObject = types.SimpleNamespace(
                objectType="adsk::fusion::Sketch")
            handler.notify(probe)
            self.assertTrue(adapter._context_updates.empty())
            handler.notify(probe)
            self.assertEqual(adapter._context_updates.get_nowait(), "fusion.sketch")

    def test_design_toolbar_context_tracks_each_cataloged_tab(self):
        adapter = load_adapter()
        ui = types.SimpleNamespace(
            activeWorkspace=types.SimpleNamespace(id="FusionSolidEnvironment"),
            activeToolbarTab=None)
        adapter._app = types.SimpleNamespace(activeEditObject=None, userInterface=ui)

        for tab_id in adapter._DESIGN_TAB_IDS:
            with self.subTest(tab_id=tab_id):
                ui.activeToolbarTab = types.SimpleNamespace(id=tab_id)
                self.assertEqual(adapter._current_context(),
                                 "fusion.tab." + tab_id.lower())

        ui.activeToolbarTab = None
        self.assertEqual(adapter._current_context(), "fusion.design")
        ui.activeToolbarTab = types.SimpleNamespace(id="UnknownFutureTab")
        self.assertEqual(adapter._current_context(), "fusion.design")
        ui.activeWorkspace = types.SimpleNamespace(id="FusionRenderEnvironment")
        ui.activeToolbarTab = types.SimpleNamespace(id="SolidTab")
        self.assertEqual(adapter._current_context(), "fusion.design")

    def test_form_context_requires_observed_workspace_and_tab(self):
        adapter = load_adapter()
        ui = types.SimpleNamespace(
            activeWorkspace=types.SimpleNamespace(id="FusionSolidEnvironment"),
            activeToolbarTab=types.SimpleNamespace(id="FormTab"))
        adapter._app = types.SimpleNamespace(activeEditObject=None, userInterface=ui)

        self.assertEqual(adapter._current_context(), "fusion.design")
        ui.activeWorkspace.id = "TSplineEnvironment"
        self.assertEqual(adapter._current_context(), "fusion.tab.formtab")
        ui.activeToolbarTab = None
        self.assertEqual(adapter._current_context(), "fusion.design")
        ui.activeToolbarTab = types.SimpleNamespace(id="ToolsTab")
        self.assertEqual(adapter._current_context(), "fusion.design")
        ui.activeToolbarTab.id = "FormTab"
        ui.activeWorkspace.id = "FusionRenderEnvironment"
        self.assertEqual(adapter._current_context(), "fusion.design")
        adapter._app.activeEditObject = types.SimpleNamespace(
            objectType="adsk::fusion::Sketch")
        self.assertEqual(adapter._current_context(), "fusion.sketch")

    def test_direct_mesh_context_requires_observed_workspace_and_tab(self):
        adapter = load_adapter()
        ui = types.SimpleNamespace(
            activeWorkspace=types.SimpleNamespace(id="FusionSolidEnvironment"),
            activeToolbarTab=types.SimpleNamespace(id="ParaMeshBaseFeatureTab"))
        adapter._app = types.SimpleNamespace(activeEditObject=None, userInterface=ui)

        self.assertNotIn("ParaMeshBaseFeatureTab", adapter._DESIGN_TAB_IDS)
        self.assertEqual(adapter._current_context(), "fusion.design")
        ui.activeWorkspace.id = "ParaMeshEnvironment"
        self.assertEqual(adapter._current_context(),
                         "fusion.tab.parameshbasefeaturetab")
        ui.activeToolbarTab = None
        self.assertEqual(adapter._current_context(), "fusion.design")
        ui.activeToolbarTab = types.SimpleNamespace(id="ParaMeshOuterTab")
        self.assertEqual(adapter._current_context(), "fusion.design")
        ui.activeToolbarTab.id = "ParaMeshBaseFeatureTab"
        ui.activeWorkspace.id = "FusionRenderEnvironment"
        self.assertEqual(adapter._current_context(), "fusion.design")
        ui.activeWorkspace.id = "ParaMeshEnvironment"
        adapter._app.activeEditObject = types.SimpleNamespace(
            objectType="adsk::fusion::Sketch")
        self.assertEqual(adapter._current_context(), "fusion.sketch")

    def test_pcb3d_context_requires_observed_workspace_and_tab(self):
        adapter = load_adapter()
        ui = types.SimpleNamespace(
            activeWorkspace=types.SimpleNamespace(id="FusionSolidEnvironment"),
            activeToolbarTab=types.SimpleNamespace(id="PCB3DTab"))
        adapter._app = types.SimpleNamespace(activeEditObject=None, userInterface=ui)

        self.assertNotIn("PCB3DTab", adapter._DESIGN_TAB_IDS)
        self.assertEqual(adapter._current_context(), "fusion.design")
        ui.activeWorkspace.id = "PCB3DEnvironment"
        self.assertEqual(adapter._current_context(), "fusion.tab.pcb3dtab")
        ui.activeToolbarTab = None
        self.assertEqual(adapter._current_context(), "fusion.design")
        ui.activeToolbarTab = types.SimpleNamespace(id="PCBSketchTab")
        self.assertEqual(adapter._current_context(), "fusion.design")
        ui.activeToolbarTab.id = "PCB3DTab"
        ui.activeWorkspace.id = "FusionRenderEnvironment"
        self.assertEqual(adapter._current_context(), "fusion.design")
        ui.activeWorkspace.id = "PCB3DEnvironment"
        adapter._app.activeEditObject = types.SimpleNamespace(
            objectType="adsk::fusion::Sketch")
        self.assertEqual(adapter._current_context(), "fusion.sketch")

    def test_package3d_context_requires_package_workspace_and_tab(self):
        adapter = load_adapter()
        ui = types.SimpleNamespace(
            activeWorkspace=types.SimpleNamespace(id="FusionSolidEnvironment"),
            activeToolbarTab=types.SimpleNamespace(id="Package3DTab"))
        adapter._app = types.SimpleNamespace(activeEditObject=None, userInterface=ui)

        self.assertNotIn("Package3DTab", adapter._DESIGN_TAB_IDS)
        self.assertEqual(adapter._current_context(), "fusion.design")
        ui.activeWorkspace.id = "Package3DEnvironment"
        self.assertEqual(adapter._current_context(), "fusion.tab.package3dtab")
        ui.activeToolbarTab = None
        self.assertEqual(adapter._current_context(), "fusion.design")
        ui.activeToolbarTab = types.SimpleNamespace(id="SolidTab")
        self.assertEqual(adapter._current_context(), "fusion.design")
        ui.activeToolbarTab.id = "Package3DTab"
        ui.activeWorkspace.id = "FusionRenderEnvironment"
        self.assertEqual(adapter._current_context(), "fusion.design")
        ui.activeWorkspace.id = "Package3DEnvironment"
        adapter._app.activeEditObject = types.SimpleNamespace(
            objectType="adsk::fusion::Sketch")
        self.assertEqual(adapter._current_context(), "fusion.sketch")

    def test_editing_sketch_overrides_toolbar_tab(self):
        adapter = load_adapter()
        adapter._app = types.SimpleNamespace(
            activeEditObject=types.SimpleNamespace(objectType="adsk::fusion::Sketch"),
            userInterface=types.SimpleNamespace(
                activeWorkspace=types.SimpleNamespace(id="FusionSolidEnvironment"),
                activeToolbarTab=types.SimpleNamespace(id="SolidTab")))

        self.assertEqual(adapter._current_context(), "fusion.sketch")

    def test_toolbar_context_change_is_emitted_once(self):
        adapter = load_adapter()
        adapter._socket = object()
        ui = types.SimpleNamespace(
            activeWorkspace=types.SimpleNamespace(id="FusionSolidEnvironment"),
            activeToolbarTab=types.SimpleNamespace(id="SolidTab"))
        adapter._app = types.SimpleNamespace(activeEditObject=None, userInterface=ui)
        handler = adapter._MotionHandler()
        probe = types.SimpleNamespace(additionalInfo='{"t":"context_probe"}')

        with patch.object(adapter.time, "monotonic", side_effect=[0.0, 0.3, 0.6]):
            handler.notify(probe)
            self.assertEqual(adapter._context_updates.get_nowait(),
                             "fusion.tab.solidtab")
            handler.notify(probe)
            self.assertTrue(adapter._context_updates.empty())
            ui.activeToolbarTab = types.SimpleNamespace(id="SurfaceTab")
            handler.notify(probe)
            self.assertEqual(adapter._context_updates.get_nowait(),
                             "fusion.tab.surfacetab")

    def test_tool_dispatch_uses_only_cataloged_command_ids(self):
        adapter = load_adapter()
        self.assertNotIn("PIMQuickReleaseCmd", adapter._TOOL_COMMAND_IDS.values())
        self.assertNotIn("PIMECOReleaseCmd", adapter._TOOL_COMMAND_IDS.values())
        executed = []
        requested = []

        def definition_for(command_id):
            requested.append(command_id)
            return types.SimpleNamespace(execute=lambda: executed.append(command_id) or True)

        ui = types.SimpleNamespace(
            activeWorkspace=types.SimpleNamespace(id="FusionSolidEnvironment"),
            commandDefinitions=types.SimpleNamespace(itemById=definition_for))
        adapter._app = types.SimpleNamespace(userInterface=ui)
        handler = adapter._MotionHandler()

        for slug, command_id in adapter._TOOL_COMMAND_IDS.items():
            with self.subTest(slug=slug):
                handler.notify(types.SimpleNamespace(additionalInfo=json.dumps(
                    {"t": "tool", "name": slug})))
                self.assertEqual(requested[-1], command_id)
                self.assertEqual(executed[-1], command_id)

        before = len(requested)
        self.assertFalse(adapter._apply_tool("FusionDeleteAllCommand"))
        self.assertEqual(len(requested), before)

    def test_tool_dispatch_is_inert_outside_design_and_when_command_missing(self):
        adapter = load_adapter()
        definitions = Mock()
        definitions.itemById.return_value = None
        ui = types.SimpleNamespace(
            activeWorkspace=types.SimpleNamespace(id="FusionRenderEnvironment"),
            commandDefinitions=definitions)
        adapter._app = types.SimpleNamespace(userInterface=ui)

        self.assertFalse(adapter._apply_tool("extrude"))
        definitions.itemById.assert_not_called()
        ui.activeWorkspace.id = "FusionSolidEnvironment"
        self.assertFalse(adapter._apply_tool("extrude"))
        definitions.itemById.assert_called_once_with("Extrude")

    def test_form_tool_dispatch_allows_only_stock_form_slugs_in_form_tab(self):
        adapter = load_adapter()
        requested = []

        def definition_for(command_id):
            requested.append(command_id)
            return types.SimpleNamespace(execute=lambda: True)

        ui = types.SimpleNamespace(
            activeWorkspace=types.SimpleNamespace(id="TSplineEnvironment"),
            activeToolbarTab=types.SimpleNamespace(id="FormTab"),
            commandDefinitions=types.SimpleNamespace(itemById=definition_for))
        adapter._app = types.SimpleNamespace(userInterface=ui)

        self.assertEqual(len(adapter._FORM_TOOL_SLUGS), 10)
        for slug in adapter._FORM_TOOL_SLUGS:
            with self.subTest(slug=slug):
                self.assertTrue(adapter._apply_tool(slug))
                self.assertEqual(requested[-1], adapter._TOOL_COMMAND_IDS[slug])
        before = len(requested)
        self.assertFalse(adapter._apply_tool("extrude"))
        ui.activeToolbarTab.id = "ToolsTab"
        self.assertFalse(adapter._apply_tool("form-box"))
        ui.activeWorkspace.id = "FusionRenderEnvironment"
        ui.activeToolbarTab.id = "FormTab"
        self.assertFalse(adapter._apply_tool("form-box"))
        self.assertEqual(len(requested), before)

    def test_direct_mesh_tool_dispatch_allows_only_stock_mesh_slugs(self):
        adapter = load_adapter()
        requested = []

        def definition_for(command_id):
            requested.append(command_id)
            return types.SimpleNamespace(execute=lambda: True)

        ui = types.SimpleNamespace(
            activeWorkspace=types.SimpleNamespace(id="ParaMeshEnvironment"),
            activeToolbarTab=types.SimpleNamespace(id="ParaMeshBaseFeatureTab"),
            commandDefinitions=types.SimpleNamespace(itemById=definition_for))
        adapter._app = types.SimpleNamespace(userInterface=ui)

        self.assertEqual(len(adapter._DIRECT_MESH_TOOL_SLUGS), 10)
        for slug in adapter._DIRECT_MESH_TOOL_SLUGS:
            with self.subTest(slug=slug):
                self.assertTrue(adapter._apply_tool(slug))
                self.assertEqual(requested[-1], adapter._TOOL_COMMAND_IDS[slug])
        before = len(requested)
        self.assertFalse(adapter._apply_tool("extrude"))
        self.assertFalse(adapter._apply_tool("mesh-tessellate"))
        ui.activeToolbarTab.id = "ParaMeshOuterTab"
        self.assertFalse(adapter._apply_tool("mesh-repair"))
        ui.activeToolbarTab = None
        self.assertFalse(adapter._apply_tool("mesh-repair"))
        ui.activeToolbarTab = types.SimpleNamespace(id="ParaMeshBaseFeatureTab")
        ui.activeWorkspace.id = "FusionRenderEnvironment"
        self.assertFalse(adapter._apply_tool("mesh-repair"))
        self.assertEqual(len(requested), before)

    def test_pcb3d_tool_dispatch_allows_only_stock_pcb3d_slugs(self):
        adapter = load_adapter()
        requested = []

        def definition_for(command_id):
            requested.append(command_id)
            return types.SimpleNamespace(execute=lambda: True)

        ui = types.SimpleNamespace(
            activeWorkspace=types.SimpleNamespace(id="PCB3DEnvironment"),
            activeToolbarTab=types.SimpleNamespace(id="PCB3DTab"),
            commandDefinitions=types.SimpleNamespace(itemById=definition_for))
        adapter._app = types.SimpleNamespace(userInterface=ui)

        self.assertEqual(len(adapter._PCB3D_TOOL_SLUGS), 10)
        for slug in adapter._PCB3D_TOOL_SLUGS:
            with self.subTest(slug=slug):
                self.assertTrue(adapter._apply_tool(slug))
                self.assertEqual(requested[-1], adapter._TOOL_COMMAND_IDS[slug])
        before = len(requested)
        self.assertFalse(adapter._apply_tool("extrude"))
        self.assertFalse(adapter._apply_tool("pcb-profile"))
        ui.activeToolbarTab.id = "PCBSketchTab"
        self.assertFalse(adapter._apply_tool("pcb3d-hole"))
        ui.activeToolbarTab = None
        self.assertFalse(adapter._apply_tool("pcb3d-hole"))
        ui.activeToolbarTab = types.SimpleNamespace(id="PCB3DTab")
        ui.activeWorkspace.id = "FusionRenderEnvironment"
        self.assertFalse(adapter._apply_tool("pcb3d-hole"))
        self.assertEqual(len(requested), before)

    def test_package3d_tool_dispatch_allows_only_package_page_slugs(self):
        adapter = load_adapter()
        requested = []

        def definition_for(command_id):
            requested.append(command_id)
            return types.SimpleNamespace(execute=lambda: True)

        ui = types.SimpleNamespace(
            activeWorkspace=types.SimpleNamespace(id="Package3DEnvironment"),
            activeToolbarTab=types.SimpleNamespace(id="Package3DTab"),
            commandDefinitions=types.SimpleNamespace(itemById=definition_for))
        adapter._app = types.SimpleNamespace(userInterface=ui)

        expected = {
            "move": "FusionMoveCommand",
            "measure": "MeasureCommand",
            "package-generator": "PackageGenerator",
            "package-axial": "cmd_id_Axial",
            "package-bga": "cmd_id_BGA",
            "package-chip": "cmd_id_Chip",
            "package-soic": "cmd_id_Soic",
            "package-qfn": "cmd_id_Qfn",
        }
        self.assertEqual(adapter._PACKAGE3D_TOOL_SLUGS, frozenset(expected))
        for slug, command_id in expected.items():
            with self.subTest(slug=slug):
                self.assertTrue(adapter._apply_tool(slug))
                self.assertEqual(requested[-1], command_id)
        before = len(requested)
        self.assertFalse(adapter._apply_tool("extrude"))
        self.assertFalse(adapter._apply_tool("pcb3d-settings"))
        self.assertFalse(adapter._apply_tool("create-pcb"))
        ui.activeToolbarTab.id = "SolidTab"
        self.assertFalse(adapter._apply_tool("package-generator"))
        ui.activeToolbarTab = None
        self.assertFalse(adapter._apply_tool("package-generator"))
        ui.activeToolbarTab = types.SimpleNamespace(id="Package3DTab")
        ui.activeWorkspace.id = "FusionRenderEnvironment"
        self.assertFalse(adapter._apply_tool("package-generator"))
        self.assertEqual(len(requested), before)

    def test_command_results_report_started_unavailable_and_error(self):
        adapter = load_adapter()
        ui = types.SimpleNamespace(
            activeWorkspace=types.SimpleNamespace(id="FusionSolidEnvironment"),
            commandDefinitions=types.SimpleNamespace(itemById=lambda _command_id:
                types.SimpleNamespace(execute=lambda: True)))
        adapter._app = types.SimpleNamespace(
            activeViewport=FakeViewport(FakeCamera(camera_type=0)),
            userInterface=ui)
        handler = adapter._MotionHandler()

        for command in (
                {"t": "tool", "name": "extrude", "id": 11},
                {"t": "tool", "name": "unknown", "id": 12},
                {"t": "view", "name": "top", "id": 13}):
            handler.notify(types.SimpleNamespace(additionalInfo=json.dumps(command)))
        adapter._app.activeViewport = None
        handler.notify(types.SimpleNamespace(additionalInfo=json.dumps(
            {"t": "view", "name": "top", "id": 14})))
        with patch.object(adapter, "_apply_view", side_effect=RuntimeError("camera failed")):
            handler.notify(types.SimpleNamespace(additionalInfo=json.dumps(
                {"t": "view", "name": "top", "id": 15})))

        results = [adapter._command_results.get_nowait() for _ in range(5)]
        self.assertEqual(results, [
            {"t": "command_result", "id": 11, "ok": True, "reason": "started"},
            {"t": "command_result", "id": 12, "ok": False, "reason": "unavailable"},
            {"t": "command_result", "id": 13, "ok": True, "reason": "started"},
            {"t": "command_result", "id": 14, "ok": False, "reason": "unavailable"},
            {"t": "command_result", "id": 15, "ok": False, "reason": "error"},
        ])

    def test_legacy_and_invalid_command_ids_do_not_produce_results(self):
        adapter = load_adapter()
        adapter._app = types.SimpleNamespace(userInterface=types.SimpleNamespace(
            activeWorkspace=types.SimpleNamespace(id="FusionSolidEnvironment"),
            commandDefinitions=types.SimpleNamespace(itemById=lambda _command_id:
                types.SimpleNamespace(execute=lambda: True))))
        handler = adapter._MotionHandler()

        for command_id in (None, True, 0, -1, 2**63, "123"):
            message = {"t": "tool", "name": "extrude"}
            if command_id is not None:
                message["id"] = command_id
            handler.notify(types.SimpleNamespace(additionalInfo=json.dumps(message)))

        self.assertTrue(adapter._command_results.empty())

    def test_socket_worker_sends_only_current_session_command_result(self):
        adapter = load_adapter()
        adapter._stop = StopAfterWaits(1)
        adapter._command_results.put({"t": "command_result", "id": 99,
                                      "ok": True, "reason": "started"})
        handler = adapter._MotionHandler()
        adapter._app = types.SimpleNamespace(
            activeEditObject=None,
            userInterface=types.SimpleNamespace(
                activeWorkspace=types.SimpleNamespace(id="FusionSolidEnvironment"),
                activeToolbarTab=types.SimpleNamespace(id="SolidTab"),
                commandDefinitions=types.SimpleNamespace(itemById=lambda _command_id:
                    types.SimpleNamespace(execute=lambda: True))),
            fireCustomEvent=lambda _event_id, payload: handler.notify(
                types.SimpleNamespace(additionalInfo=payload)))

        class Connection:
            def __init__(self):
                self.sent = []
                self.reads = 0

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return None

            def settimeout(self, _seconds):
                pass

            def sendall(self, payload):
                self.sent.append(payload)

            def recv(self, _size):
                self.reads += 1
                if self.reads == 1:
                    return b'{"t":"tool","name":"extrude","id":7}\n'
                if self.reads == 2:
                    raise adapter.socket.timeout()
                return b""

        connection = Connection()
        with patch.object(adapter.socket, "create_connection", return_value=connection):
            adapter._connection_loop()

        self.assertIn(b'{"t":"command_result","id":7,"ok":true,"reason":"started"}\n',
                      connection.sent)
        self.assertFalse(any(b'"id":99' in packet for packet in connection.sent))

    def test_connection_routes_symbolic_tool_once_to_main_thread_handler(self):
        adapter = load_adapter()
        adapter._stop = StopAfterWaits(1)
        executed = []
        ui = types.SimpleNamespace(
            activeWorkspace=types.SimpleNamespace(id="FusionSolidEnvironment"),
            activeToolbarTab=types.SimpleNamespace(id="SolidTab"),
            commandDefinitions=types.SimpleNamespace(itemById=lambda command_id:
                types.SimpleNamespace(execute=lambda: executed.append(command_id) or True)))
        handler = adapter._MotionHandler()
        adapter._app = types.SimpleNamespace(
            activeEditObject=None,
            userInterface=ui,
            fireCustomEvent=lambda _event_id, payload: handler.notify(
                types.SimpleNamespace(additionalInfo=payload)))

        class Connection:
            def __init__(self):
                self.reads = 0

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return None

            def settimeout(self, _seconds):
                pass

            def sendall(self, _payload):
                pass

            def recv(self, _size):
                self.reads += 1
                if self.reads == 1:
                    return b'{"t":"tool","name":"extrude"}\n'
                return b""

        with patch.object(adapter.socket, "create_connection", return_value=Connection()):
            adapter._connection_loop()

        self.assertEqual(executed, ["Extrude"])

    def test_failed_idle_reconnects_do_not_fire_rest_events(self):
        adapter = load_adapter()
        adapter._stop = StopAfterWaits(3)
        events = []
        adapter._queue_event = events.append

        with patch.object(adapter.socket, "create_connection",
                          side_effect=ConnectionRefusedError) as connect:
            adapter._connection_loop()

        self.assertEqual(connect.call_count, 3)
        self.assertEqual(events, [])

    def test_session_disconnect_fires_one_rest_event(self):
        adapter = load_adapter()
        adapter._stop = StopAfterWaits(1)
        events = []
        def queue_event(message):
            events.append(message)
            return True
        adapter._queue_event = queue_event

        class Connection:
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return None

            def settimeout(self, _seconds):
                pass

            def sendall(self, _payload):
                pass

            def recv(self, _size):
                return b""

        with patch.object(adapter.socket, "create_connection",
                          return_value=Connection()):
            adapter._connection_loop()

        self.assertEqual(events, [{"t": "rest"}])

    def test_disconnect_retries_rest_after_inflight_motion(self):
        adapter = load_adapter()
        sent = []
        waits = []
        adapter._pending = True  # Motion is still in Fusion's event queue.
        adapter._app = types.SimpleNamespace(
            fireCustomEvent=lambda _event_id, payload: sent.append(payload))

        def wait(delay):
            waits.append(delay)
            adapter._pending = False  # The in-flight handler finishes.

        adapter._stop = types.SimpleNamespace(is_set=lambda: False, wait=wait)
        adapter._queue_rest_when_ready()

        self.assertEqual(waits, [0.01])
        self.assertEqual(sent, ['{"t":"rest"}'])

    def test_falsey_fire_result_does_not_repeat_one_shot_view(self):
        for result in (None, False):
            with self.subTest(result=result):
                adapter = load_adapter()
                observed = []
                adapter._apply_view = observed.append
                handler = adapter._MotionHandler()

                def fire(_event_id, payload):
                    handler.notify(types.SimpleNamespace(additionalInfo=payload))
                    return result

                adapter._app = types.SimpleNamespace(fireCustomEvent=fire)
                view_queue = [{"t": "view", "name": "front"}]
                if adapter._queue_event(view_queue[0]):
                    view_queue.pop(0)
                if view_queue:
                    adapter._queue_event(view_queue[0])

                self.assertEqual(observed, ["front"])
                self.assertEqual(view_queue, [])
                self.assertFalse(adapter._pending)

    def test_rotation_accumulates_after_standard_front_view(self):
        adapter = load_adapter()
        viewport = FakeViewport(FakeCamera(camera_type=1))
        adapter._app = types.SimpleNamespace(activeViewport=viewport, log=lambda _: None)
        axes = (0.0, 0.0, 0.0, 0.7, 0.0, 0.0)

        adapter._apply_motion(axes)
        first_height = viewport.camera.eye.z
        adapter._last_frame_at = None  # Give the second frame the same elapsed time.
        adapter._apply_motion(axes)

        self.assertGreater(first_height, 0.0)
        self.assertGreater(viewport.camera.eye.z, first_height)
        self.assertEqual(viewport.camera.viewOrientation, 0)
        self.assertGreaterEqual(viewport.refresh_count, 1)

    def test_view_assignment_never_sets_view_orientation(self):
        adapter = load_adapter()
        viewport = FakeViewport(FakeCamera(camera_type=0))
        adapter._app = types.SimpleNamespace(activeViewport=viewport)
        viewport._camera.eye = point(0.0, -8.0, 3.0)

        adapter._apply_view("front")

        self.assertEqual(viewport.camera.orientation_set_count, 0)
        self.assertEqual(viewport.camera.eye.z, 0.0)
        self.assertLess(viewport.camera.eye.y, 0.0)
        self.assertTrue(viewport.camera.isFitView)
        self.assertTrue(viewport.camera.isSmoothTransition)
        self.assertEqual(viewport.refresh_count, 0)

    def test_top_uses_viewcube_direction_without_changing_target(self):
        adapter = load_adapter()
        viewport = FakeViewport(FakeCamera(camera_type=0))
        adapter._app = types.SimpleNamespace(activeViewport=viewport)
        viewport._camera.eye = point(2.0, -8.0, 3.0)
        viewport._camera.target = point(1.0, 2.0, 3.0)

        adapter._apply_view("top")

        self.assertEqual(viewport.camera.orientation_set_count, 0)
        self.assertEqual((viewport.camera.target.x, viewport.camera.target.y,
                          viewport.camera.target.z), (1.0, 2.0, 3.0))
        self.assertAlmostEqual(viewport.camera.eye.x, 1.0)
        self.assertAlmostEqual(viewport.camera.eye.y, 2.0)
        self.assertGreater(viewport.camera.eye.z, 3.0)
        self.assertTrue(viewport.camera.isFitView)
        self.assertTrue(viewport.camera.isSmoothTransition)

    def test_view_preserves_perspective_angle(self):
        adapter = load_adapter()
        viewport = FakeViewport(FakeCamera(camera_type=1))
        viewport._camera.perspectiveAngle = 0.81
        adapter._app = types.SimpleNamespace(activeViewport=viewport)

        adapter._apply_view("top")

        self.assertAlmostEqual(viewport.camera.perspectiveAngle, 0.81)

    def test_roll_view_preserves_framing_and_animates_in_both_directions(self):
        for camera_type in (0, 1):
            with self.subTest(camera_type=camera_type):
                adapter = load_adapter()
                viewport = FakeViewport(FakeCamera(camera_type=camera_type))
                viewport._camera.eye = point(1.0, -8.0, 3.0)
                viewport._camera.target = point(1.0, 2.0, 3.0)
                viewport._camera.perspectiveAngle = 0.81
                adapter._app = types.SimpleNamespace(activeViewport=viewport)
                before = viewport.camera

                adapter._apply_view("roll90")
                clockwise = viewport.camera
                self.assertAlmostEqual(clockwise.upVector.x, -1.0)
                self.assertEqual((clockwise.eye.x, clockwise.eye.y, clockwise.eye.z),
                                 (before.eye.x, before.eye.y, before.eye.z))
                self.assertEqual((clockwise.target.x, clockwise.target.y,
                                  clockwise.target.z),
                                 (before.target.x, before.target.y, before.target.z))
                if camera_type == 0:
                    self.assertEqual(clockwise.extents, before.extents)
                else:
                    self.assertEqual(clockwise.perspectiveAngle,
                                     before.perspectiveAngle)
                self.assertFalse(clockwise.isFitView)
                self.assertTrue(clockwise.isSmoothTransition)
                self.assertEqual(clockwise.viewOrientation, 0)
                self.assertEqual(clockwise.orientation_set_count, 1)
                self.assertEqual(viewport.assignment_count, 1)

                adapter._apply_view("roll90-ccw")
                restored = viewport.camera
                self.assertAlmostEqual(restored.upVector.x, 0.0)
                self.assertAlmostEqual(restored.upVector.z, 1.0)
                self.assertFalse(restored.isFitView)
                self.assertTrue(restored.isSmoothTransition)
                self.assertEqual(restored.orientation_set_count, 1)

    def test_roll_immediately_after_top_view_has_no_intermediate_pose_jump(self):
        adapter = load_adapter()
        viewport = FakeViewport(FakeCamera(camera_type=0))
        adapter._app = types.SimpleNamespace(activeViewport=viewport)

        adapter._apply_view("top")
        before = viewport.camera
        self.assertEqual(before.viewOrientation, 3)
        self.assertEqual(viewport.assignment_count, 1)

        adapter._apply_view("roll90")
        after = viewport.camera
        self.assertEqual(viewport.assignment_count, 2)
        self.assertEqual(after.viewOrientation, 0)
        self.assertEqual(after.orientation_set_count, 1)
        self.assertEqual((after.eye.x, after.eye.y, after.eye.z),
                         (before.eye.x, before.eye.y, before.eye.z))
        self.assertEqual((after.target.x, after.target.y, after.target.z),
                         (before.target.x, before.target.y, before.target.z))
        self.assertEqual(after.extents, before.extents)
        self.assertTrue(after.isSmoothTransition)

    def test_fit_preserves_orientation_and_home_uses_fitted_iso(self):
        adapter = load_adapter()
        viewport = FakeViewport(FakeCamera(camera_type=0))
        adapter._app = types.SimpleNamespace(activeViewport=viewport)

        adapter._apply_view("fit")
        self.assertEqual(viewport.camera.viewOrientation, 3)
        self.assertTrue(viewport.camera.isFitView)
        self.assertTrue(viewport.camera.isSmoothTransition)

        adapter._apply_view("home")
        self.assertEqual(viewport.camera.orientation_set_count, 0)
        self.assertGreater(viewport.camera.eye.x, 0.0)
        self.assertLess(viewport.camera.eye.y, 0.0)
        self.assertGreater(viewport.camera.eye.z, 0.0)
        self.assertTrue(viewport.camera.isFitView)
        self.assertTrue(viewport.camera.isSmoothTransition)

    def test_orthographic_zoom_scales_preserved_extents(self):
        adapter = load_adapter()
        viewport = FakeViewport(FakeCamera(camera_type=0))
        adapter._app = types.SimpleNamespace(activeViewport=viewport, log=lambda _: None)

        adapter._apply_motion((0.0, 1.0, 0.0, 0.0, 0.0, 0.0))

        width, height = viewport.camera.extents
        self.assertLess(width, 20.0)
        self.assertAlmostEqual(width / height, 2.0)
        self.assertEqual(viewport.camera.viewOrientation, 0)
        self.assertEqual(viewport.refresh_count, 1)

    def test_motion_redraw_is_rate_limited_and_rest_flushes_final_pose(self):
        adapter = load_adapter()
        viewport = FakeViewport(FakeCamera(camera_type=1))
        adapter._app = types.SimpleNamespace(activeViewport=viewport, log=lambda _: None)
        axes = (0.0, 0.0, 0.0, 0.5, 0.0, 0.0)

        with patch.object(adapter.time, "monotonic", side_effect=[10.0, 10.01, 10.02]):
            adapter._apply_motion(axes)
            first_eye = viewport.camera.eye.z
            adapter._apply_motion(axes)
            final_eye = viewport.camera.eye.z
            self.assertEqual(viewport.refresh_count, 1)
            self.assertGreater(final_eye, first_eye)
            adapter._MotionHandler().notify(
                types.SimpleNamespace(additionalInfo='{"t":"rest"}'))

        self.assertEqual(viewport.refresh_count, 2)
        self.assertFalse(adapter._refresh_pending)


if __name__ == "__main__":
    unittest.main()
