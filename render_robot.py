#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12,<3.13"
# dependencies = ["mujoco", "fast-simplification", "pillow", "numpy", "numba"]
# ///
"""Render a local wireframe from VisionRobotDemo's MuJoCo model, outside the browser."""
from pathlib import Path

import fast_simplification
import mujoco as mj
import numpy as np
from numba import njit
from PIL import Image, ImageFilter

source = (Path.home() / "Documents/vr_green_industrial_avp/VisionRobotDemo/VisionRobotDemo"
          / "Resources/Robot/v3_0_alpha_locomanipulator/v3_0_alpha_locomanipulator.base.xml")


def robot():
    model = mj.MjModel.from_xml_path(str(source))
    pose = mj.MjData(model)
    angles = {
        "neck_yaw": -.16, "neck_pitch": .12,
        "left_shoulder_pitch": .08, "left_shoulder_roll": .20,
        "left_shoulder_yaw": -.33, "left_elbow_pitch": -1.44,
        "right_shoulder_pitch": -.46, "right_shoulder_roll": -.10,
        "right_shoulder_yaw": .16, "right_elbow_pitch": -1.4,
    }
    for name, angle in angles.items():
        pose.joint(name + "_joint").qpos[:] = angle
    mj.mj_forward(model, pose)
    for i in range(model.ngeom):
        geom = model.geom(i)
        if geom.type[0] != mj.mjtGeom.mjGEOM_MESH or geom.rgba[3] < .5:
            continue
        mesh = model.mesh(geom.dataid[0])
        start, count = mesh.vertadr[0], mesh.vertnum[0]
        vertices = model.mesh_vert[start:start+count] @ pose.geom_xmat[i].reshape(3, 3).T + pose.geom_xpos[i]
        if vertices[:, 2].max() < 0:
            continue
        start, count = mesh.faceadr[0], mesh.facenum[0]
        faces = model.mesh_face[start:start+count].copy()
        # Preserve detail on the outer panels while reducing subpixel mechanical detail.
        budget = 180 + int(6500 * np.linalg.norm(np.ptp(vertices, axis=0)))
        if count > budget:
            vertices, faces = fast_simplification.simplify(vertices, faces, target_count=budget)
        yield vertices[faces]


@njit
def rasterize(triangles, height, width):
    depth = np.full((height, width), -1e6, dtype=np.float32)
    ink = np.zeros((height, width), dtype=np.uint8)
    for tri in triangles:
        ax, ay, az = tri[0]
        bx, by, bz = tri[1]
        cx, cy, cz = tri[2]
        area = (bx-ax)*(cy-ay) - (cx-ax)*(by-ay)
        if abs(area) < .001:
            continue
        ha = abs(area)/np.hypot(bx-cx, by-cy)
        hb = abs(area)/np.hypot(ax-cx, ay-cy)
        hc = abs(area)/np.hypot(ax-bx, ay-by)
        for y in range(max(0, int(min(ay, by, cy))), min(height, int(max(ay, by, cy))+1)):
            for x in range(max(0, int(min(ax, bx, cx))), min(width, int(max(ax, bx, cx))+1)):
                u = ((bx-x)*(cy-y) - (cx-x)*(by-y))/area
                v = ((cx-x)*(ay-y) - (ax-x)*(cy-y))/area
                w = 1-u-v
                if min(u, v, w) < 0:
                    continue
                z = u*az + v*bz + w*cz
                if z > depth[y, x]:
                    depth[y, x] = z
                    distance = min(ha*u, hb*v, hc*w)
                    ink[y, x] = 185 if distance < 1.55 else 5
    # Give occluding contours extra weight, independent of tessellation density.
    outline = np.zeros_like(ink)
    for y in range(1, height-1):
        for x in range(1, width-1):
            near = depth[y, x]
            far = min(depth[y-1, x], depth[y+1, x], depth[y, x-1], depth[y, x+1])
            if near-far > 13:
                outline[y, x] = 255
    return ink, outline


def render():
    triangles = np.concatenate(list(robot()))
    yaw, pitch = np.radians([33, 8])
    eye = np.array([np.cos(yaw)*np.cos(pitch), np.sin(yaw)*np.cos(pitch), np.sin(pitch)])
    right = np.array([-np.sin(yaw), np.cos(yaw), 0])
    projected = triangles @ np.stack([right, np.cross(right, eye), eye]).T
    projected *= 3600
    projected[:, :, :2] -= projected[:, :, :2].min(axis=(0, 1)) - 15
    width = int(projected[:, :, 0].max()) + 16
    height = 3230
    ink, outline = rasterize(projected, height, width)
    contours = Image.fromarray(outline).filter(ImageFilter.MaxFilter(7))
    alpha = np.maximum(ink, np.asarray(contours))
    alpha[-420:] = alpha[-420:] * np.linspace(1, 0, 420)[:, None]
    image = Image.new("RGBA", (width, height), "#1648ed")
    image.putalpha(Image.fromarray(alpha))
    image.thumbnail((2000, 2000), Image.Resampling.LANCZOS)
    image.save(Path(__file__).parent / "media/stills/robot.png", optimize=True)


if __name__ == "__main__":
    render()
