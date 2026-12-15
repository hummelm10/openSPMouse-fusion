# SPDX-License-Identifier: GPL-3.0-only WITH OpenSPMouse-Fusion-exception
"""Small, Fusion-independent vector calculations for camera navigation."""

import math


def add(a, b):
    return tuple(x + y for x, y in zip(a, b))


def sub(a, b):
    return tuple(x - y for x, y in zip(a, b))


def scale(a, factor):
    return tuple(x * factor for x in a)


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])


def length(a):
    return math.sqrt(dot(a, a))


def normalized(a, fallback=(0.0, 0.0, 1.0)):
    magnitude = length(a)
    return scale(a, 1.0 / magnitude) if magnitude > 1e-9 else fallback


def standard_view_basis(front_eye_to_target, front_up, name):
    """Return target-to-eye and screen-up unit vectors in the ViewCube frame."""
    forward = normalized(front_eye_to_target)
    up = normalized(sub(front_up, scale(forward, dot(front_up, forward))))
    right = normalized(cross(forward, up))
    if name == "front":
        eye = scale(forward, -1.0)
    elif name == "back":
        eye = forward
    elif name == "left":
        eye = scale(right, -1.0)
    elif name == "right":
        eye = right
    elif name == "top":
        eye, up = up, forward
    elif name == "bottom":
        eye, up = scale(up, -1.0), scale(forward, -1.0)
    elif name in ("iso", "home"):
        eye = normalized(add(add(right, scale(forward, -1.0)), up))
        up = normalized(sub(up, scale(eye, dot(up, eye))))
    else:
        raise ValueError("Unsupported standard view: " + name)
    return eye, up


def rotate(vector, axis, angle):
    """Rodrigues rotation of vector around a unit axis."""
    axis = normalized(axis)
    sine, cosine = math.sin(angle), math.cos(angle)
    return add(add(scale(vector, cosine), scale(cross(axis, vector), sine)),
               scale(axis, dot(axis, vector) * (1.0 - cosine)))


def zoom_factor(raw_toward, seconds):
    """Scale perspective distance or orthographic extents for cap push/pull."""
    toward = max(-1.0, min(1.0, float(raw_toward)))
    elapsed = max(0.0, min(float(seconds), 0.05))
    return math.exp(-toward * 1.5 * elapsed)


def move_camera(eye, target, up, axes, seconds):
    """Return a camera pose after one bounded frame of SpacePilot motion."""
    seconds = max(0.0, min(float(seconds), 0.05))
    if seconds == 0:
        return eye, target, up
    raw_tx, raw_ty, raw_tz, raw_rx, raw_ry, raw_rz = (
        max(-1.0, min(1.0, float(v))) for v in axes)
    # The cap's X/Y/Z point right/toward/down; the view's point right/up/toward.
    tx, ty, tz = raw_tx, -raw_tz, raw_ty
    rx, ry, rz = raw_rx, -raw_rz, raw_ry
    offset = sub(eye, target)
    distance = max(length(offset), 1e-2)
    toward = normalized(offset)
    upright = normalized(sub(up, scale(toward, dot(up, toward))), (0.0, 0.0, 1.0))
    right = normalized(cross(upright, toward), (1.0, 0.0, 0.0))

    # Move the camera against cap translation so the model follows the cap.
    pan = add(scale(right, -tx * 0.6 * distance * seconds),
              scale(upright, -ty * 0.6 * distance * seconds))
    target = add(target, pan)
    distance = max(1e-2, min(1e6, distance * zoom_factor(tz, seconds)))
    offset = scale(toward, distance)

    # Rotation is inverse camera motion around the current model pivot.
    offset = rotate(offset, right, -rx * 2.0 * seconds)
    upright = rotate(upright, right, -rx * 2.0 * seconds)
    offset = rotate(offset, upright, -ry * 2.0 * seconds)
    upright = rotate(upright, normalized(offset), -rz * 2.0 * seconds)
    eye = add(target, offset)
    return eye, target, normalized(upright)
