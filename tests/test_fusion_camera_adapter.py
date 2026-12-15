# SPDX-License-Identifier: GPL-3.0-only WITH OpenSPMouse-Fusion-exception
"""Check camera assignment ordering against the documented Fusion API behavior."""

import copy
import importlib.util
import pathlib
import sys
import types
import unittest
from unittest.mock import patch


def point(x, y, z):
    return types.SimpleNamespace(x=x, y=y, z=z)


class FakeCamera:
    def __init__(self, camera_type):
        self.cameraType = camera_type
        self._orientation = 3  # FrontViewOrientation
        self.eye = point(0.0, -10.0, 0.0)
        self.target = point(0.0, 0.0, 0.0)
        self.upVector = point(0.0, 0.0, 1.0)
        self.extents = (20.0, 10.0)
        self.isFitView = False
        self.isSmoothTransition = False

    @property
    def viewOrientation(self):
        return self._orientation

    @viewOrientation.setter
    def viewOrientation(self, value):
        self._orientation = value
        # The documented setter resets camera values except cameraType.
        self.eye = point(0.0, -10.0, 0.0)
        self.target = point(0.0, 0.0, 0.0)
        self.upVector = point(0.0, 0.0, 1.0)
        self.extents = (10.0, 10.0)

    def getExtents(self):
        return True, *self.extents

    def setExtents(self, width, height):
        self.extents = (width, height)
        return True


class FakeViewport:
    def __init__(self, camera):
        self._camera = camera
        self.refresh_count = 0

    @property
    def camera(self):
        return copy.deepcopy(self._camera)

    @camera.setter
    def camera(self, value):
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
        ArbitraryViewOrientation=0, FrontViewOrientation=3)
    core.Application = types.SimpleNamespace(log=lambda _: None)
    adsk = types.ModuleType("adsk")
    adsk.core = core
    source = (pathlib.Path(__file__).resolve().parents[1] /
              "OpenSPMouseFusion" / "OpenSPMouseFusion.py")
    spec = importlib.util.spec_from_file_location("openspmouse_fusion_test", source)
    module = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, {"adsk": adsk, "adsk.core": core}):
        spec.loader.exec_module(module)
    return module


class CameraAdapterTests(unittest.TestCase):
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
        adapter._queue_event = events.append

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
        self.assertEqual(viewport.refresh_count, 0)

    def test_view_assignment_is_visible_without_forced_refresh(self):
        adapter = load_adapter()
        viewport = FakeViewport(FakeCamera(camera_type=0))
        adapter._app = types.SimpleNamespace(activeViewport=viewport)
        viewport._camera.eye = point(0.0, -8.0, 3.0)

        adapter._apply_view("front")

        self.assertEqual(viewport.camera.viewOrientation, 3)
        self.assertEqual(viewport.camera.eye.z, 0.0)
        self.assertEqual(viewport.refresh_count, 0)

    def test_orthographic_zoom_scales_preserved_extents(self):
        adapter = load_adapter()
        viewport = FakeViewport(FakeCamera(camera_type=0))
        adapter._app = types.SimpleNamespace(activeViewport=viewport, log=lambda _: None)

        adapter._apply_motion((0.0, 1.0, 0.0, 0.0, 0.0, 0.0))

        width, height = viewport.camera.extents
        self.assertLess(width, 20.0)
        self.assertAlmostEqual(width / height, 2.0)
        self.assertEqual(viewport.camera.viewOrientation, 0)
        self.assertEqual(viewport.refresh_count, 0)


if __name__ == "__main__":
    unittest.main()
