"""Camera of a photograph from hand-picked points (numpy only, no Blender).

A photograph of a handheld is taken either from close by (strong perspective)
or from far away (nearly parallel lines).  The camera is therefore described by
its scale at the device and by the reciprocal distance, which stays well
behaved for both cases:

    X, Y, Z = R * (device point - reference point)      (Y down, Z away)
    u = cu + s * (X + tx) / (1 + k * Z)
    v = cv + s * (Y + ty) / (1 + k * Z)

s is in pixels per mm at the reference point, k is 1/distance in 1/mm and
s / k is the focal length in pixels.  One optional radial term covers phone
lenses.  Device points are x right, y down, z out of the front, in mm.
"""
# SPDX-FileCopyrightText: 2026 Koen Kooi
# SPDX-License-Identifier: GPL-2.0-or-later

import math

import numpy as np

# Device axes are x right, y down, z towards the viewer: left-handed.  Flip z to
# get the usual camera axes for a device seen square from the front.
FLIP = np.diag([1.0, 1.0, -1.0])
OUTWARD = {"front": (0, 0, 1), "back": (0, 0, -1), "left": (-1, 0, 0), "right": (1, 0, 0),
           "top": (0, -1, 0), "bottom": (0, 1, 0)}


def rotation(vector):
    vector = np.asarray(vector, float)
    angle = np.linalg.norm(vector)
    if angle < 1e-12:
        return np.eye(3)
    x, y, z = vector / angle
    cross = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + math.sin(angle) * cross + (1 - math.cos(angle)) * cross @ cross


def rotation_vector(matrix):
    angle = math.acos(max(-1.0, min(1.0, (np.trace(matrix) - 1) / 2)))
    if angle < 1e-9:
        return np.zeros(3)
    if math.pi - angle < 1e-6:
        values, vectors = np.linalg.eigh((matrix + np.eye(3)) / 2)
        return vectors[:, np.argmax(values)] * angle
    axis = np.array([matrix[2, 1] - matrix[1, 2], matrix[0, 2] - matrix[2, 0],
                     matrix[1, 0] - matrix[0, 1]]) / (2 * math.sin(angle))
    return axis * angle


class Camera:
    """A solved photograph.  `project` and `unproject` are the two uses."""

    def __init__(self, matrix, tx, ty, s, k, cu, cv, radial, reference, size):
        self.matrix, self.tx, self.ty = np.asarray(matrix, float), tx, ty
        self.s, self.k, self.cu, self.cv = s, k, cu, cv
        self.radial, self.reference = radial, np.asarray(reference, float)
        self.size = tuple(size)

    @property
    def focal(self):
        """Focal length in pixels (infinite for a parallel projection)."""
        return self.s / self.k if self.k > 1e-9 else math.inf

    def coordinates(self, points):
        return (np.asarray(points, float) - self.reference) @ FLIP @ self.matrix.T

    def project(self, points):
        axes = self.coordinates(np.atleast_2d(points))
        depth = 1 + self.k * axes[:, 2]
        x = self.s * (axes[:, 0] + self.tx) / depth
        y = self.s * (axes[:, 1] + self.ty) / depth
        scale = 1 + self.radial * (x * x + y * y) / (self.size[0] ** 2 + self.size[1] ** 2) * 4
        return np.stack([self.cu + x * scale, self.cv + y * scale], axis=1)

    def pixels_per_mm(self, points):
        """Local scale, to express a pixel distance in mm at the device."""
        return self.s / (1 + self.k * self.coordinates(np.atleast_2d(points))[:, 2])

    def undistort(self, pixels):
        offset = np.atleast_2d(np.asarray(pixels, float)) - [self.cu, self.cv]
        ideal = offset.copy()
        norm = (self.size[0] ** 2 + self.size[1] ** 2) / 4
        for _ in range(20):
            ideal = offset / (1 + self.radial * (ideal ** 2).sum(1, keepdims=True) / norm)
        return ideal

    def unproject(self, pixels, axis, value):
        """Device points on the plane `axis` = `value` (axis 'x', 'y' or 'z')."""
        index = "xyz".index(axis)
        result = []
        rows = self.matrix @ FLIP
        for x, y in self.undistort(pixels):
            # s*(X + tx) - x*(1 + k*Z) = 0 and the same for y: linear in the point.
            system = np.stack([self.s * rows[0] - x * self.k * rows[2],
                               self.s * rows[1] - y * self.k * rows[2],
                               np.eye(3)[index]])
            right = np.array([x - self.s * self.tx, y - self.s * self.ty,
                              value - self.reference[index]])
            result.append(np.linalg.solve(system, right) + self.reference)
        return np.array(result)

    def eye(self):
        """Position of the lens in device mm (far away for parallel views)."""
        k = max(self.k, 1e-5)
        point = np.array([-self.tx, -self.ty, -1 / k])
        return self.reference + FLIP @ self.matrix.T @ point

    def axes(self):
        """Right, down and forward of the picture as device vectors."""
        return [FLIP @ row for row in self.matrix]


def _pack(matrix, tx, ty, s, k, extra):
    return np.concatenate([rotation_vector(matrix), [tx, ty, math.log(s), k * 100], extra])


def _camera(parameters, reference, size, centre, free_centre, free_radial):
    extra = list(parameters[7:])
    cu, cv = centre
    if free_centre:
        cu, cv = cu + extra.pop(0) * 100, cv + extra.pop(0) * 100
    radial = extra.pop(0) if free_radial else 0.0
    return Camera(rotation(parameters[:3]), parameters[3], parameters[4],
                  math.exp(min(max(parameters[5], -20), 20)), abs(parameters[6]) / 100,
                  cu, cv, radial, reference, size)


def _refine(start, residual, steps=200):
    """Levenberg-Marquardt with a numeric Jacobian."""
    parameters, damping = start.copy(), 1e-2
    values = residual(parameters)
    cost = values @ values
    for _ in range(steps):
        jacobian = np.empty((len(values), len(parameters)))
        for index in range(len(parameters)):
            step = 1e-6 * max(1.0, abs(parameters[index]))
            moved = parameters.copy()
            moved[index] += step
            jacobian[:, index] = (residual(moved) - values) / step
        normal = jacobian.T @ jacobian
        gradient = jacobian.T @ values
        improved = False
        for _ in range(12):
            delta = np.linalg.lstsq(normal + damping * np.diag(np.diag(normal) + 1e-9),
                                    -gradient, rcond=None)[0]
            trial = residual(parameters + delta)
            if np.isfinite(trial).all() and trial @ trial < cost:
                gain = cost - trial @ trial
                parameters, values, cost = parameters + delta, trial, trial @ trial
                damping, improved = max(damping / 5, 1e-12), True
                break
            damping *= 4
        if not improved or gain < 1e-12 * max(cost, 1e-12):
            break
    return parameters, cost


def dlt(points, pixels):
    """Direct linear transform: the 3x4 projection of at least six points that do
    not lie in one plane.  Returns (rotation, tx, ty, s, k), or None."""
    points, pixels = np.asarray(points, float), np.asarray(pixels, float)
    if len(points) < 6 or np.linalg.svd(points - points.mean(0))[1][2] < 1.0:
        return None
    scale_3d, scale_2d = np.abs(points).max(), np.abs(pixels).max()
    model, picture = (points / scale_3d) @ FLIP, pixels / scale_2d
    rows = []
    for (x, y, z), (u, v) in zip(model, picture):
        rows.append([x, y, z, 1, 0, 0, 0, 0, -u * x, -u * y, -u * z, -u])
        rows.append([0, 0, 0, 0, x, y, z, 1, -v * x, -v * y, -v * z, -v])
    projection = np.linalg.svd(np.array(rows))[2][-1].reshape(3, 4)
    projection[:, :3] /= scale_3d
    projection[:2] *= scale_2d
    if projection[2, 3] < 0:
        projection = -projection
    third = np.linalg.norm(projection[2, :3])
    distance = projection[2, 3]
    if distance <= 0:
        return None
    # Picture centre at the origin: rows 0 and 1 are s*r, up to pixel offsets.
    r2 = projection[2, :3] / max(third, 1e-15)
    r0 = projection[0, :3] - (projection[0, :3] @ r2) * r2
    r1 = projection[1, :3] - (projection[1, :3] @ r2) * r2
    s = (np.linalg.norm(r0) + np.linalg.norm(r1)) / 2 / distance
    u, _, vt = np.linalg.svd(np.stack([r0 / np.linalg.norm(r0), r1 / np.linalg.norm(r1), r2]))
    matrix = u @ vt
    if np.linalg.det(matrix) < 0:
        return None
    return matrix, projection[0, 3] / distance / s, projection[1, 3] / distance / s, s, \
        third / distance


def solve(points, pixels, size, centre="middle", radial=False, weights=None, view=None,
          distance=None, straight=False):
    """Find the camera.

    points  device mm, pixels  photo pixels, size  photo (width, height).
    centre  "middle" for an uncropped photo, "free" when the picture was cropped
            (needs more points), or an (u, v) pair.
    view    optional side facing the camera ("front", "back", "left", "right",
            "top", "bottom"); breaks ties when all points lie in one plane.
    distance  rough distance of the lens in mm, for points that all lie in one plane
            square to the view: they cannot tell the distance.
    straight  the photo looks square at `view`; for points in one plane, which hardly
            show a small tilt.  A strong tilt in the points still wins.
    """
    points, pixels = np.asarray(points, float), np.asarray(pixels, float)
    weights = np.ones(len(points)) if weights is None else np.asarray(weights, float)
    middle = (size[0] / 2, size[1] / 2) if isinstance(centre, str) else tuple(centre)
    free = centre == "free"
    unknowns = 7 + 2 * free + bool(radial)
    if 2 * len(points) < unknowns:
        raise ValueError(f"{len(points)} points cannot fix {unknowns} unknowns")
    reference = points.mean(0)
    spread = np.linalg.norm(points - reference, axis=1).mean()
    picture_spread = np.linalg.norm(pixels - pixels.mean(0), axis=1).mean()

    def residual(parameters):
        camera = _camera(parameters, reference, size, middle, free, radial)
        depth = 1 + camera.k * camera.coordinates(points)[:, 2]
        error = (camera.project(points) - pixels) * weights[:, None]
        penalty = np.where(depth < 0.05, 1e4 * (0.05 - depth), 0.0)
        result = [error.ravel(), penalty]
        if free:                       # a crop moves the centre, but not wildly
            result.append((np.array([camera.cu, camera.cv]) - middle) / max(size) * 0.5)
        if radial:
            result.append([camera.radial * 2.0])
        if distance:
            result.append([(camera.k * distance - 1) * 3.0])
        if straight:                   # 5 degrees weigh like an error of 2 % of the picture
            forward = camera.axes()[2]
            result.append(np.delete(forward, np.argmax(np.abs(OUTWARD[view]))) * picture_spread / 4)
        return np.concatenate(result)

    extra = [0.0] * (2 * free + bool(radial))
    starts = []
    linear = dlt(points - reference, pixels - np.array(middle))
    if linear:
        starts.append(_pack(*linear, extra))
    normal = {"front": (0, 0), "back": (0, 180), "left": (0, -90), "right": (0, 90),
              "top": (90, 0), "bottom": (-90, 0)}
    sides = [normal[view]] if view else list(normal.values())
    for tilt, turn in sides:
        for roll in range(0, 360, 45):
            for lean in ((0, 0), (30, 0), (-30, 0), (0, 30), (0, -30)):
                matrix = rotation([0, 0, math.radians(roll)]) \
                    @ rotation([math.radians(tilt + lean[0]), 0, 0]) \
                    @ rotation([0, math.radians(turn + lean[1]), 0])
                s = picture_spread / spread * 1.2
                offset = (pixels.mean(0) - middle) / s
                starts.append(_pack(matrix, offset[0], offset[1], s, 1 / 400, extra))
    best = None
    for start in starts:
        parameters, cost = _refine(start, residual, steps=25)
        if view:
            forward = _camera(parameters, reference, size, middle, free, radial).axes()[2]
            if np.dot(forward, OUTWARD[view]) > 0:
                continue
        if best is None or cost < best[1]:
            best = parameters, cost
    if best is None:
        raise ValueError(f"no camera found that looks at the {view} side")
    parameters, _ = _refine(best[0], residual, steps=400)
    if math.exp(parameters[5]) < 0.2 * picture_spread / spread:
        raise ValueError("no camera fits these points; is a side mirrored?")
    camera = _camera(parameters, reference, size, middle, free, radial)
    return camera


def selftest():
    """Known cameras must come back from exact and from noisy points."""
    generator = np.random.default_rng(1)
    box = np.array([[x, y, z] for x in (0, 75) for y in (0, 120) for z in (0, 16)], float)
    flat = np.array([[x, y, 16.0] for x in (5, 37, 70) for y in (5, 50, 110)], float)
    for name, points, tilt, k, view in (("box", box, (0.5, 0.4, 0.2), 1 / 300, None),
                                        ("far box", box, (-0.4, 0.6, 2.0), 1e-5, None),
                                        ("flat", flat, (0.3, -0.35, 0.1), 1 / 250, "front")):
        truth = Camera(rotation(tilt), 3, -5, 9.0, k, 750, 1000, 0.0, points.mean(0), (1500, 2000))
        for noise in (0.0, 1.0):
            pixels = truth.project(points) + generator.normal(0, 1, (len(points), 2)) * noise
            camera = solve(points, pixels, (1500, 2000), view=view)
            probe = np.array([[20, 30, 16.0], [60, 90, 16.0], [37, 60, 16.0]])
            error = np.linalg.norm(camera.project(probe) - truth.project(probe), axis=1).max() / 9
            back = np.abs(camera.unproject(camera.project(probe), "z", 16.0) - probe).max()
            print(f"camera {name}, {noise:.0f} px noise: {error:.4f} mm, back-projection {back:.1e} mm")
            assert error < (1e-4 if noise == 0 else 0.35) and back < 1e-6
