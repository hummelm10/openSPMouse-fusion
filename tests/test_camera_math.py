# SPDX-License-Identifier: GPL-3.0-only WITH OpenSPMouse-Fusion-exception
import math
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "OpenSPMouseFusion"))
from camera_math import move_camera, roll_up_vector, standard_view_basis, zoom_factor


class CameraMathTests(unittest.TestCase):
    def test_standard_views_follow_the_viewcube_frame(self):
        front = (0.0, 1.0, 0.0)
        up = (0.0, 0.0, 1.0)
        expected = {
            "front": (0.0, -1.0, 0.0),
            "back": (0.0, 1.0, 0.0),
            "left": (-1.0, 0.0, 0.0),
            "right": (1.0, 0.0, 0.0),
            "top": (0.0, 0.0, 1.0),
            "bottom": (0.0, 0.0, -1.0),
        }
        for name, direction in expected.items():
            with self.subTest(name=name):
                eye, screen_up = standard_view_basis(front, up, name)
                self.assertEqual(eye, direction)
                self.assertAlmostEqual(sum(a * b for a, b in zip(eye, screen_up)), 0.0)
        eye, screen_up = standard_view_basis(front, up, "iso")
        self.assertGreater(eye[0], 0.0)
        self.assertLess(eye[1], 0.0)
        self.assertGreater(eye[2], 0.0)
        self.assertAlmostEqual(sum(a * b for a, b in zip(eye, screen_up)), 0.0)

    def test_y_up_viewcube_rotates_standard_views(self):
        eye, screen_up = standard_view_basis((0.0, 0.0, -1.0), (0.0, 1.0, 0.0), "top")
        self.assertEqual(eye, (0.0, 1.0, 0.0))
        self.assertEqual(screen_up, (0.0, 0.0, -1.0))

    def test_zoom_factor_matches_projection_scale(self):
        inward = zoom_factor(0.8, 0.05)
        outward = zoom_factor(-0.8, 0.05)
        self.assertLess(inward, 1.0)
        self.assertGreater(outward, 1.0)
        self.assertAlmostEqual(inward * outward, 1.0)
        self.assertEqual(zoom_factor(0.8, 0.0), 1.0)

    def test_quarter_roll_rotates_screen_clockwise_and_reverses_cleanly(self):
        eye = (0.0, -10.0, 0.0)
        target = (0.0, 0.0, 0.0)
        up = (0.0, 0.0, 1.0)
        clockwise = roll_up_vector(eye, target, up)
        counterclockwise = roll_up_vector(eye, target, up, clockwise=False)

        self.assertAlmostEqual(clockwise[0], -1.0)
        self.assertAlmostEqual(counterclockwise[0], 1.0)
        self.assertAlmostEqual(clockwise[2], 0.0)
        restored = roll_up_vector(eye, target, clockwise, clockwise=False)
        for actual, expected in zip(restored, up):
            self.assertAlmostEqual(actual, expected)

    def test_four_quarter_rolls_preserve_orthogonal_unit_up(self):
        eye = (4.0, -8.0, 6.0)
        target = (1.0, 2.0, 3.0)
        up = (0.2, 0.1, 0.9)
        initial = roll_up_vector(eye, target, up, clockwise=False)
        up = initial
        outward = tuple(a - b for a, b in zip(eye, target))
        for _ in range(4):
            up = roll_up_vector(eye, target, up)
            self.assertAlmostEqual(sum(x * y for x, y in zip(up, outward)), 0.0)
            self.assertAlmostEqual(math.sqrt(sum(x * x for x in up)), 1.0)
        for actual, expected in zip(up, initial):
            self.assertAlmostEqual(actual, expected)

    def test_rest_keeps_camera_unchanged(self):
        pose = ((0.0, 0.0, 10.0), (0.0, 0.0, 0.0), (0.0, 1.0, 0.0))
        self.assertEqual(pose, move_camera(*pose, (0, 0, 0, 0, 0, 0), 1 / 30))

    def test_all_axes_keep_finite_orthogonal_camera(self):
        pose = ((0.0, 0.0, 10.0), (0.0, 0.0, 0.0), (0.0, 1.0, 0.0))
        for _ in range(600):
            pose = move_camera(*pose, (0.6, -0.2, 0.4, 0.3, -0.5, 0.7), 1 / 30)
        eye, target, up = pose
        self.assertTrue(all(math.isfinite(value) for vector in pose for value in vector))
        toward = tuple(a - b for a, b in zip(eye, target))
        self.assertAlmostEqual(sum(a * b for a, b in zip(toward, up)), 0.0, places=5)
        self.assertGreater(math.sqrt(sum(x * x for x in toward)), 0.001)

    def test_each_axis_moves_its_expected_camera_degree_of_freedom(self):
        pose = ((0.0, 0.0, 10.0), (0.0, 0.0, 0.0), (0.0, 1.0, 0.0))
        axes = [tuple(1.0 if i == axis else 0.0 for i in range(6))
                for axis in range(6)]
        tx, ty, tz, rx, ry, rz = [move_camera(*pose, axis, 1 / 30)
                                  for axis in axes]
        self.assertLess(tx[1][0], 0.0)
        self.assertEqual(tx[1][1], 0.0)
        self.assertLess(ty[0][2], pose[0][2])
        self.assertEqual(ty[1], pose[1])
        self.assertGreater(tz[1][1], 0.0)
        self.assertEqual(tz[1][0], 0.0)
        self.assertNotEqual(rx[0][1], pose[0][1])
        self.assertEqual(ry[0], pose[0])
        self.assertNotEqual(ry[2][0], pose[2][0])
        self.assertNotEqual(rz[0][0], pose[0][0])
        self.assertEqual(rz[2], pose[2])


if __name__ == "__main__":
    unittest.main()
