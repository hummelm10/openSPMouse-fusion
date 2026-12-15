# SPDX-License-Identifier: GPL-3.0-only WITH OpenSPMouse-Fusion-exception
"""Personal OpenSPMouse adapter. No Autodesk or 3Dconnexion source is bundled."""

import importlib
import json
import os
import queue
import socket
import sys
import threading
import time
import traceback

import adsk.core
import adsk.fusion

sys.path.insert(0, os.path.dirname(__file__))
import camera_math

importlib.reload(camera_math)
move_camera = camera_math.move_camera


_EVENT_ID = "OpenSPMouseFusionMotionV1"
_HOST = "127.0.0.1"
_PORT = 39030
_MOTION_HZ = 60.0
_REFRESH_HZ = 30.0
_CONTEXT_HZ = 4.0
_DESIGN_WORKSPACE_ID = "FusionSolidEnvironment"
_FORM_WORKSPACE_ID = "TSplineEnvironment"
_FORM_TAB_ID = "FormTab"
_DIRECT_MESH_WORKSPACE_ID = "ParaMeshEnvironment"
_DIRECT_MESH_TAB_ID = "ParaMeshBaseFeatureTab"
_PCB3D_WORKSPACE_ID = "PCB3DEnvironment"
_PCB3D_TAB_ID = "PCB3DTab"
_PACKAGE3D_WORKSPACE_ID = "Package3DEnvironment"
_PACKAGE3D_TAB_ID = "Package3DTab"
_FORM_TOOL_SLUGS = frozenset({
    "form-box", "form-plane", "form-cylinder", "edit-form", "form-insert-edge",
    "form-sphere", "form-torus", "form-quadball", "form-pipe", "form-face",
})
_DIRECT_MESH_TOOL_SLUGS = frozenset({
    "insert-mesh", "mesh-repair", "mesh-remesh", "mesh-reduce",
    "mesh-plane-cut", "measure", "mesh-face-groups", "mesh-direct-edit",
    "mesh-smooth", "mesh-combine",
})
_PCB3D_TOOL_SLUGS = frozenset({
    "pcb3d-edit-outline", "pcb3d-define-board", "pcb3d-create-sketch",
    "pcb3d-hole", "pcb3d-move-component", "pcb3d-flip-component",
    "pcb3d-link-2d", "pcb3d-settings", "measure", "interference",
})
_PACKAGE3D_TOOL_SLUGS = frozenset({
    "move", "measure", "package-generator", "package-axial",
    "package-bga", "package-chip", "package-soic", "package-qfn",
})
# IDs observed through Fusion's public toolbar API. Keep these as IDs rather
# than displayed tab names, which are localized and can change with layout.
_DESIGN_TAB_IDS = frozenset({
    "SolidTab", "SurfaceTab", "ParaMeshOuterTab",
    "SheetMetalTab", "PlasticTab", "AssemblyTab", "ManageTab",
    "ToolsTab", "PCBTab", "BasefeatureSolidTab",
    "BasefeatureSurfaceTab", "SketchTab", "EditSnapshotTab",
})
_CONTEXT_PROBE_MARKER = "enable-fusion-context-probe"
_CONTEXT_PROBE_OUTPUT = "fusion-context-probe.json"
_MAX_CONTEXT_PROBE_RECORDS = 64
# Only symbolic actions with catalog-confirmed public command IDs can be
# started by loopback messages. Never resolve a caller-supplied command ID.
_TOOL_COMMAND_IDS = {
    "create-sketch": "SketchCreate",
    "extrude": "Extrude",
    "revolve": "Revolve",
    "sweep": "Sweep",
    "loft": "SolidLoft",
    "fillet": "FusionFilletEdgesCommand",
    "chamfer": "FusionChamferCommand",
    "hole": "FusionHoleCommand",
    "surface-extrude": "SurfaceExtrude",
    "surface-revolve": "SurfaceRevolve",
    "surface-sweep": "SurfaceSweep",
    "surface-loft": "SurfaceLoft",
    "surface-patch": "FusionSurfacePatchCommand",
    "surface-ruled": "FusionSurfaceRuledCommand",
    "surface-offset": "FusionSurfaceOffsetCommand",
    "surface-trim": "FusionSurfaceTrimCommand",
    "surface-stitch": "FusionSurfaceStitchCommand",
    "surface-unstitch": "FusionSurfaceUnStitchCommand",
    "insert-mesh": "ParaMeshInsertAlignCommand",
    "mesh-tessellate": "ParaMeshTessellateCommand",
    "mesh-face-groups": "ParaMeshCalculateFaceGroupsCommand",
    "mesh-direct-edit": "ParaMeshBaseFeatureCreateCommand",
    "mesh-smooth": "ParaMeshSmoothCommand",
    "mesh-combine": "ParaMeshCombineCommand",
    "mesh-repair": "ParaMeshRepairCommand",
    "mesh-remesh": "ParaMeshRemeshCommand",
    "mesh-reduce": "ParaMeshReduceCommand",
    "mesh-plane-cut": "ParaMeshPlaneCutCommand",
    "form-box": "TSplinePrimitiveBoxCommand",
    "form-plane": "TSplinePrimitivePlaneCommand",
    "form-cylinder": "TSplinePrimitiveCylinderCommand",
    "form-sphere": "TSplinePrimitiveSphereCommand",
    "form-torus": "TSplinePrimitiveTorusCommand",
    "form-quadball": "TSplinePrimitiveQuadBallCommand",
    "form-pipe": "TSplinePrimitivePipe",
    "form-face": "TSplineAppendFaceCommand",
    "edit-form": "TSplineEditCommand",
    "form-insert-edge": "TSplineInsertEdgeCommand",
    "sheet-flange": "FusionSheetMetalFlangeCommand",
    "sheet-hem": "FusionSheetMetalHemFlangeCommand",
    "sheet-loft": "FusionSheetMetalLoftCommand",
    "sheet-fold": "SheetMetalFoldCmd",
    "sheet-unfold": "FusionSheetmetalUnfoldCommand",
    "sheet-convert": "ConvertToSheetMetalCmd",
    "thread": "FusionThreadCommand",
    "rib": "FusionRibCommand",
    "web": "FusionWebCommand",
    "shell": "FusionShellBodyCommand",
    "draft": "FusionDraftCommand",
    "insert-component": "FusionImportCommandFromToolbar",
    "new-component": "FusionCreateNewComponentCommand",
    "joint": "JointAssembleCmdNew",
    "joint-origin": "JointOrigin",
    "as-built-joint": "JointAsBuiltCmd",
    "rigid-group": "RigidGroupCmd",
    "motion-study": "FusionMotionStudyCommand",
    "move": "FusionMoveCommand",
    "align": "AlignCmd",
    "measure": "MeasureCommand",
    "bill-of-materials": "MaterializedBomHybridCmd",
    "print-3d": "ThreeDprintCmdDef",
    "modeling-tools": "ModelingToggleCmdDef",
    "nest-preparation": "MSFNestAuthoringCmd",
    "manage-materials": "MaterialCommand",
    "compute-all": "FusionComputeAllCommand",
    "interference": "InterferenceCheckCommand",
    "pcb3d-edit-outline": "PCB3DBoardOutlineEditCommand",
    "pcb3d-define-board": "PCBEditBoardCmd",
    "pcb3d-create-sketch": "PCBSketchCreationCmd",
    "pcb3d-hole": "PCBHoleCmd",
    "pcb3d-move-component": "PCB3DMoveComponentsCmd",
    "pcb3d-flip-component": "PCB3DFlipComponentCmd",
    "pcb3d-link-2d": "PCBLinkToBrdCmd",
    "pcb3d-settings": "PCB3DConfigCmd",
    "create-pcb": "PCBCreateCmd",
    "pcb-profile": "PCBDefineBoardCmd",
    "edit-eagle-profile": "PCBBoardSketchEditCmd",
    "move-pcb-components": "PCBMoveComponentsCmd",
    "pcb-status": "PCBStatusCmd",
    "pcb-copy-eagle-profile": "PCBImprintCmd",
    "pcb-flip-component": "PCBFlipComponentCmd",
    "ucs": "CoordinateSystemCommand",
    "offset-plane": "ConstructionPlaneOffsetFromPlaneCommand",
    "canvas": "FusionAddCanvasCommand",
    "package-generator": "PackageGenerator",
    "package-axial": "cmd_id_Axial",
    "package-bga": "cmd_id_BGA",
    "package-chip": "cmd_id_Chip",
    "package-soic": "cmd_id_Soic",
    "package-qfn": "cmd_id_Qfn",
    "press-pull": "FusionPressPullCommand",
    "sketch-arc": "ArcThreePoint",
    "sketch-slot": "ShapeSlotCenterToCenter",
    "sketch-trim": "TrimSketchCmd",
    "sketch-offset": "Offset",
    "sketch-mirror": "MirrorSketchCommand",
    "edit-face": "EditFaceCommand",
    "scale": "ModifyScale",
    "combine": "FusionCombineCommand",
}
_app = None
_event = None
_handler = None
_thread = None
_stop = threading.Event()
_socket = None
_pending = False
_pending_lock = threading.Lock()
_last_frame_at = None
_last_applied_pose = None
_camera_override_logged = False
_last_refresh_at = None
_refresh_pending = False
_last_context = None
_last_context_sample_at = None
_context_updates = queue.SimpleQueue()
_command_results = queue.SimpleQueue()
_context_probe_updates = queue.SimpleQueue()
_context_probe_enabled = False
_last_context_probe_signature = None
_context_probe_records = []


def _current_context():
    # Fusion's active edit target is a Sketch only while editing that sketch.
    # Read this only on Fusion's main thread, never on the socket worker.
    target = _app.activeEditObject
    if target is not None and target.objectType == adsk.fusion.Sketch.classType():
        return "fusion.sketch"
    ui = getattr(_app, "userInterface", None)
    if ui is None:
        return "fusion.design"
    try:
        workspace = ui.activeWorkspace
        if workspace is None:
            return "fusion.design"
        tab = ui.activeToolbarTab
        tab_id = tab.id if tab is not None else None
        if workspace.id == _FORM_WORKSPACE_ID:
            return "fusion.tab.formtab" if tab_id == _FORM_TAB_ID else "fusion.design"
        if workspace.id == _DIRECT_MESH_WORKSPACE_ID:
            return ("fusion.tab.parameshbasefeaturetab"
                    if tab_id == _DIRECT_MESH_TAB_ID else "fusion.design")
        if workspace.id == _PCB3D_WORKSPACE_ID:
            return ("fusion.tab.pcb3dtab"
                    if tab_id == _PCB3D_TAB_ID else "fusion.design")
        if workspace.id == _PACKAGE3D_WORKSPACE_ID:
            return ("fusion.tab.package3dtab"
                    if tab_id == _PACKAGE3D_TAB_ID else "fusion.design")
        if workspace.id != _DESIGN_WORKSPACE_ID:
            return "fusion.design"
    except (AttributeError, RuntimeError):
        # Older Fusion builds or transient workspace switches can have no tab.
        return "fusion.design"
    return ("fusion.tab." + tab_id.lower()
            if tab_id in _DESIGN_TAB_IDS else "fusion.design")


def _probe_directory():
    local_app_data = os.environ.get("LOCALAPPDATA")
    return os.path.join(local_app_data, "OpenSPMouse") if local_app_data else None


def _probe_id(value):
    return value if isinstance(value, str) and len(value) <= 128 else None


def _probe_property(value, name):
    try:
        return getattr(value, name) if value is not None else None
    except (AttributeError, RuntimeError):
        return None


def _probe_bool(value):
    return value if isinstance(value, bool) else None


def _sample_context_probe():
    """Read UI IDs on Fusion's main thread; file I/O stays on the socket worker."""
    global _last_context_probe_signature
    if not _context_probe_enabled:
        return
    ui = _probe_property(_app, "userInterface")
    workspace = _probe_property(ui, "activeWorkspace")
    tab = _probe_property(ui, "activeToolbarTab")
    edit_object = _probe_property(_app, "activeEditObject")
    active_command = _probe_property(ui, "activeCommand")
    design_workspace = None
    workspaces = _probe_property(ui, "workspaces")
    try:
        if workspaces is not None:
            design_workspace = workspaces.itemById(_DESIGN_WORKSPACE_ID)
    except (AttributeError, RuntimeError):
        pass
    form_tab = None
    tabs = _probe_property(design_workspace, "toolbarTabs")
    try:
        if tabs is not None:
            form_tab = tabs.itemById("FormTab")
    except (AttributeError, RuntimeError):
        if tabs is not None:
            try:
                form_tab = next((item for item in tabs
                                 if _probe_property(item, "id") == "FormTab"), None)
            except (TypeError, RuntimeError):
                pass
    values = (
        _probe_id(_probe_property(workspace, "id")),
        _probe_id(_probe_property(tab, "id")),
        _probe_id(_probe_property(edit_object, "objectType")),
        _probe_id(_probe_property(active_command, "id")),
        _probe_bool(_probe_property(form_tab, "isActive")),
        _probe_bool(_probe_property(form_tab, "isVisible")),
    )
    if values == _last_context_probe_signature:
        return
    _last_context_probe_signature = values
    _context_probe_updates.put(dict(zip((
        "activeWorkspaceId", "activeToolbarTabId", "activeEditObjectType",
        "activeCommandId", "formTabIsActive", "formTabIsVisible"), values)))


def _write_context_probe_record(record):
    directory = _probe_directory()
    if directory is None:
        return
    _context_probe_records.append(record)
    del _context_probe_records[:-_MAX_CONTEXT_PROBE_RECORDS]
    os.makedirs(directory, exist_ok=True)
    output = os.path.join(directory, _CONTEXT_PROBE_OUTPUT)
    temporary = output + ".tmp"
    try:
        with open(temporary, "w", encoding="utf-8") as stream:
            json.dump({"schemaVersion": 1, "records": _context_probe_records}, stream)
            stream.write("\n")
        os.replace(temporary, output)
    finally:
        if os.path.exists(temporary):
            os.remove(temporary)


def _sample_context():
    global _last_context, _last_context_sample_at
    now = time.monotonic()
    if (_last_context is not None and _last_context_sample_at is not None and
            now - _last_context_sample_at < 1.0 / _CONTEXT_HZ):
        return
    _last_context_sample_at = now
    value = _current_context()
    _sample_context_probe()
    if value != _last_context:
        _last_context = value
        _context_updates.put(value)


def _pose_to_tuples(camera):
    return ((camera.eye.x, camera.eye.y, camera.eye.z),
            (camera.target.x, camera.target.y, camera.target.z),
            (camera.upVector.x, camera.upVector.y, camera.upVector.z))


def _pose_changed(expected, current):
    distance = max(1.0, camera_math.length(camera_math.sub(expected[0], expected[1])))
    return (camera_math.length(camera_math.sub(expected[0], current[0])) > 0.005 * distance
            or camera_math.length(camera_math.sub(expected[1], current[1])) > 0.005 * distance
            or camera_math.length(camera_math.sub(expected[2], current[2])) > 0.005)


def _apply_motion(axes):
    global _last_frame_at, _last_applied_pose, _camera_override_logged
    global _last_refresh_at, _refresh_pending
    viewport = _app.activeViewport
    if viewport is None:
        return
    now = time.monotonic()
    seconds = min(now - _last_frame_at, 0.05) if _last_frame_at is not None else 1.0 / _MOTION_HZ
    _last_frame_at = now
    if not any(axes):
        return
    camera = viewport.camera
    current_pose = _pose_to_tuples(camera)
    if (_last_applied_pose is not None and not _camera_override_logged
            and _pose_changed(_last_applied_pose, current_pose)):
        _app.log("OpenSPMouse Fusion: viewport camera changed between motion frames; "
                 "another controller or Fusion may be updating the view")
        _camera_override_logged = True
    eye, target, up = current_pose
    eye, target, up = move_camera(eye, target, up, axes, seconds)

    is_orthographic = camera.cameraType == adsk.core.CameraTypes.OrthographicCameraType
    if is_orthographic:
        has_extents, width, height = camera.getExtents()
        if not has_extents:
            raise RuntimeError("Fusion did not provide orthographic camera extents")

    # A standard view can retain its ViewCube orientation when the pose is edited.
    # Set arbitrary first: Fusion resets camera values when viewOrientation is set.
    if camera.viewOrientation != adsk.core.ViewOrientations.ArbitraryViewOrientation:
        camera.viewOrientation = adsk.core.ViewOrientations.ArbitraryViewOrientation
    camera.isFitView = False
    if is_orthographic:
        factor = camera_math.zoom_factor(axes[1], seconds)
        if not camera.setExtents(width * factor, height * factor):
            raise RuntimeError("Fusion rejected orthographic camera extents")
    camera.eye = adsk.core.Point3D.create(*eye)
    camera.target = adsk.core.Point3D.create(*target)
    camera.upVector = adsk.core.Vector3D.create(*up)
    camera.isSmoothTransition = False
    viewport.camera = camera
    _last_applied_pose = _pose_to_tuples(viewport.camera)
    # Fusion can accept camera values without repainting until another UI event.
    # Refresh at a bounded rate so motion remains visible without monopolizing
    # the main thread with redundant redraws.
    if _last_refresh_at is None or now - _last_refresh_at >= 1.0 / _REFRESH_HZ:
        viewport.refresh()
        _last_refresh_at = now
        _refresh_pending = False
    else:
        _refresh_pending = True


def _apply_view(name):
    global _last_applied_pose
    viewport = _app.activeViewport
    if viewport is None:
        return False
    camera = viewport.camera
    if name in ("roll90", "roll90-ccw"):
        eye = (camera.eye.x, camera.eye.y, camera.eye.z)
        target = (camera.target.x, camera.target.y, camera.target.z)
        up = camera_math.roll_up_vector(
            eye, target,
            (camera.upVector.x, camera.upVector.y, camera.upVector.z),
            clockwise=name == "roll90")
        if camera.viewOrientation != adsk.core.ViewOrientations.ArbitraryViewOrientation:
            # Fusion's standard-orientation setter resets camera values. Do
            # this on the detached Camera, then restore everything before the
            # single viewport assignment so there is no intermediate jump.
            is_orthographic = camera.cameraType == adsk.core.CameraTypes.OrthographicCameraType
            if is_orthographic:
                has_extents, width, height = camera.getExtents()
                if not has_extents:
                    raise RuntimeError("Fusion did not provide orthographic camera extents")
            else:
                perspective_angle = camera.perspectiveAngle
            camera.viewOrientation = adsk.core.ViewOrientations.ArbitraryViewOrientation
            if is_orthographic:
                if not camera.setExtents(width, height):
                    raise RuntimeError("Fusion rejected orthographic camera extents")
            else:
                camera.perspectiveAngle = perspective_angle
        camera.eye = adsk.core.Point3D.create(*eye)
        camera.target = adsk.core.Point3D.create(*target)
        camera.upVector = adsk.core.Vector3D.create(*up)
        # A roll changes orientation only. Retain the current pivot, scale,
        # orthographic extents and perspective angle instead of fitting again.
        camera.isFitView = False
        camera.isSmoothTransition = True
        viewport.camera = camera
        _last_applied_pose = None
        return True
    if name != "fit":
        # Build the standard views directly from the ViewCube frame. Setting
        # viewOrientation resets Fusion's pose and can make the first part of an
        # animated transition jump, even when set on a temporary camera.
        front = viewport.frontEyeDirection
        upright = viewport.frontUpDirection
        direction, up = camera_math.standard_view_basis(
            (front.x, front.y, front.z), (upright.x, upright.y, upright.z), name)
        target = (camera.target.x, camera.target.y, camera.target.z)
        distance = max(camera_math.length(camera_math.sub(
            (camera.eye.x, camera.eye.y, camera.eye.z), target)), 1e-2)
        camera.target = adsk.core.Point3D.create(*target)
        camera.eye = adsk.core.Point3D.create(*camera_math.add(
            target, camera_math.scale(direction, distance)))
        camera.upVector = adsk.core.Vector3D.create(*up)
    # Fit preserves the current orientation; the other views use the pose
    # above. Fusion computes the final model framing on this single assignment.
    camera.isFitView = True
    camera.isSmoothTransition = True
    viewport.camera = camera
    _last_applied_pose = None
    return True


def _apply_tool(slug):
    """Start an allowlisted native Fusion command on Fusion's main thread."""
    command_id = _TOOL_COMMAND_IDS.get(slug)
    if command_id is None:
        return False
    ui = getattr(_app, "userInterface", None)
    if ui is None:
        return False
    try:
        workspace = ui.activeWorkspace
        if workspace is None:
            return False
        if workspace.id == _FORM_WORKSPACE_ID:
            tab = ui.activeToolbarTab
            if tab is None or tab.id != _FORM_TAB_ID or slug not in _FORM_TOOL_SLUGS:
                return False
        elif workspace.id == _DIRECT_MESH_WORKSPACE_ID:
            tab = ui.activeToolbarTab
            if (tab is None or tab.id != _DIRECT_MESH_TAB_ID
                    or slug not in _DIRECT_MESH_TOOL_SLUGS):
                return False
        elif workspace.id == _PCB3D_WORKSPACE_ID:
            tab = ui.activeToolbarTab
            if (tab is None or tab.id != _PCB3D_TAB_ID
                    or slug not in _PCB3D_TOOL_SLUGS):
                return False
        elif workspace.id == _PACKAGE3D_WORKSPACE_ID:
            tab = ui.activeToolbarTab
            if (tab is None or tab.id != _PACKAGE3D_TAB_ID
                    or slug not in _PACKAGE3D_TOOL_SLUGS):
                return False
        elif workspace.id != _DESIGN_WORKSPACE_ID:
            return False
        definition = ui.commandDefinitions.itemById(command_id)
        return bool(definition.execute()) if definition is not None else False
    except (AttributeError, RuntimeError):
        # A command can disappear or become unavailable as Fusion switches UI
        # contexts. The mapped action remains editable in OpenSPMouse.
        return False


def _queue_command_result(message, ok, reason):
    # A result may only identify a command from this connection. Reject bool,
    # which is an int subclass in Python, and IDs outside a signed 64-bit range.
    command_id = message.get("id")
    if (isinstance(command_id, bool) or not isinstance(command_id, int) or
            not 0 < command_id <= 2**63 - 1):
        return
    _command_results.put({"t": "command_result", "id": command_id,
                          "ok": bool(ok), "reason": reason})


class _MotionHandler(adsk.core.CustomEventHandler):
    def notify(self, args):
        global _pending, _last_frame_at, _last_applied_pose
        global _refresh_pending, _last_refresh_at
        message = None
        command_result = None
        try:
            message = json.loads(args.additionalInfo)
            kind = message.get("t")
            if kind == "motion":
                axes = tuple(float(message.get(key, 0.0)) for key in
                             ("tx", "ty", "tz", "rx", "ry", "rz"))
                _apply_motion(axes)
            elif kind == "rest":
                if _refresh_pending:
                    viewport = _app.activeViewport
                    if viewport is not None:
                        viewport.refresh()
                        _last_refresh_at = time.monotonic()
                    _refresh_pending = False
                _last_frame_at = None
                _last_applied_pose = None
            elif kind == "view":
                started = _apply_view(str(message.get("name", "")))
                command_result = (started, "started" if started else "unavailable")
            elif kind == "tool":
                started = _apply_tool(str(message.get("name", "")))
                command_result = (started, "started" if started else "unavailable")
            if _socket is not None and kind in ("motion", "rest", "view", "tool", "context_probe"):
                _sample_context()
        except Exception:
            if (command_result is None and isinstance(message, dict) and
                    message.get("t") in ("view", "tool")):
                command_result = (False, "error")
            adsk.core.Application.log("OpenSPMouse Fusion event error:\n" + traceback.format_exc())
        finally:
            if command_result is not None:
                _queue_command_result(message, *command_result)
            with _pending_lock:
                _pending = False


def _queue_event(message):
    global _pending
    with _pending_lock:
        if _pending:
            return False
        _pending = True
    try:
        # Fusion can report a falsey return even when the handler receives the
        # event. Treat a call that did not raise as queued so one-shot commands
        # such as view.front are removed instead of replayed every frame.
        _app.fireCustomEvent(_EVENT_ID, json.dumps(message, separators=(",", ":")))
        return True
    except Exception:
        pass
    with _pending_lock:
        _pending = False
    return False


def _queue_rest_when_ready():
    # A disconnect can race a queued motion event. Wait for its handler to
    # release the single-event gate, then clear motion and flush the last view.
    while not _stop.is_set():
        if _queue_event({"t": "rest"}):
            return
        _stop.wait(0.01)


def _connection_loop():
    global _socket, _last_context, _last_context_sample_at
    while not _stop.is_set():
        had_session = False
        try:
            with socket.create_connection((_HOST, _PORT), timeout=2.0) as connection:
                _socket = connection
                connection.settimeout(0.005)
                while not _context_updates.empty():
                    _context_updates.get_nowait()
                while not _command_results.empty():
                    _command_results.get_nowait()
                while not _context_probe_updates.empty():
                    _context_probe_updates.get_nowait()
                _last_context = None
                _last_context_sample_at = None
                connection.sendall(b'{"t":"hello","app":"openspmouse-fusion"}\n')
                had_session = True
                buffer = b""
                current = {"t": "rest"}
                rest_pending = False
                command_queue = []
                next_frame = time.monotonic()
                next_context_probe = next_frame
                while not _stop.is_set():
                    try:
                        packet = connection.recv(4096)
                        if not packet:
                            break
                        buffer += packet
                        if len(buffer) > 32768:
                            buffer = b""
                        while b"\n" in buffer:
                            raw, buffer = buffer.split(b"\n", 1)
                            if len(raw) > 4096:
                                continue
                            try:
                                message = json.loads(raw)
                            except (ValueError, UnicodeDecodeError):
                                continue
                            if not isinstance(message, dict):
                                continue
                            if message.get("t") == "motion":
                                current = message
                                rest_pending = False
                            elif message.get("t") == "rest":
                                current = message
                                rest_pending = True
                            elif message.get("t") in ("view", "tool"):
                                command_queue.append(message)
                    except socket.timeout:
                        pass
                    now = time.monotonic()
                    if now >= next_frame:
                        if command_queue and _queue_event(command_queue[0]):
                            command_queue.pop(0)
                        elif rest_pending and _queue_event({"t": "rest"}):
                            rest_pending = False
                        elif current.get("t") == "motion":
                            _queue_event(current)
                        elif now >= next_context_probe:
                            _queue_event({"t": "context_probe"})
                        next_frame = now + 1.0 / _MOTION_HZ
                        if now >= next_context_probe:
                            next_context_probe = now + 1.0 / _CONTEXT_HZ
                    while not _context_updates.empty():
                        value = _context_updates.get_nowait()
                        connection.sendall((json.dumps({"t": "context", "value": value},
                                                       separators=(",", ":")) + "\n").encode("utf-8"))
                    while not _command_results.empty():
                        result = _command_results.get_nowait()
                        connection.sendall((json.dumps(result, separators=(",", ":")) +
                                            "\n").encode("utf-8"))
                    while not _context_probe_updates.empty():
                        record = _context_probe_updates.get_nowait()
                        try:
                            _write_context_probe_record(record)
                        except (OSError, ValueError):
                            # Diagnostic I/O must never stop navigation.
                            pass
        except (OSError, ValueError):
            pass
        finally:
            _socket = None
            if had_session and not _stop.is_set():
                _queue_rest_when_ready()
        _stop.wait(1.0)


def run(context):
    global _app, _event, _handler, _thread, _last_frame_at
    global _last_applied_pose, _camera_override_logged
    global _last_refresh_at, _refresh_pending
    global _context_probe_enabled, _last_context_probe_signature, _context_probe_records
    try:
        _app = adsk.core.Application.get()
        _event = _app.registerCustomEvent(_EVENT_ID)
        _handler = _MotionHandler()
        _event.add(_handler)
        _stop.clear()
        _last_frame_at = None
        _last_applied_pose = None
        _camera_override_logged = False
        _last_refresh_at = None
        _refresh_pending = False
        directory = _probe_directory()
        _context_probe_enabled = (directory is not None and os.path.isfile(
            os.path.join(directory, _CONTEXT_PROBE_MARKER)))
        _last_context_probe_signature = None
        _context_probe_records = []
        _thread = threading.Thread(target=_connection_loop, name="OpenSPMouse Fusion", daemon=True)
        _thread.start()
    except Exception:
        print("OpenSPMouse Fusion startup error:\n" + traceback.format_exc())


def stop(context):
    global _event, _handler, _thread, _socket
    _stop.set()
    if _socket is not None:
        try:
            _socket.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
    if _thread is not None:
        _thread.join(timeout=2.0)
        _thread = None
    if _event is not None:
        if _handler is not None:
            _event.remove(_handler)
        _app.unregisterCustomEvent(_EVENT_ID)
    _event = None
    _handler = None
