"""Khatm capture hood ("cone") — generates cone.stl.

A hollow rectangular frustum. The phone lies screen-up on the top plate with its camera
over the window; the open bottom rests on the bisht. It fixes the working distance at the
same height the buyer uses (~15 cm, 2x zoom), keeps the phone parallel to the fabric, and
blocks stray shop light. An LED strip with a paper diffuser goes on the inner walls near
the top; the cable exits through the notch.

The window is oversized so no exact camera position is needed: slide the phone until the
camera island sits over the window and the zari fills the screen.

All dimensions in mm. Print in matte black PLA UPSIDE DOWN (top plate flat on the bed),
no supports needed: the walls lean outward only ~15 degrees from vertical.
"""
from pathlib import Path

import trimesh

HEIGHT = 150.0          # top plate underside to fabric = camera working distance
BOTTOM = (150.0, 120.0)  # outer size of the open bottom (covers 2x field of view at 150 mm)
TOP = (70.0, 70.0)       # outer size of the frustum at the top
WALL = 2.4
PLATE = (110.0, 110.0, 3.0)  # top plate the phone rests on (w, d, thickness)
WINDOW = (60.0, 60.0)        # camera window in the plate
NOTCH = (12.0, 8.0)          # cable notch at the bottom edge (w, h)


def frustum(bottom, top, height):
    bw, bd = bottom[0] / 2, bottom[1] / 2
    tw, td = top[0] / 2, top[1] / 2
    v = [(-bw, -bd, 0), (bw, -bd, 0), (bw, bd, 0), (-bw, bd, 0),
         (-tw, -td, height), (tw, -td, height), (tw, td, height), (-tw, td, height)]
    return trimesh.convex.convex_hull(trimesh.points.PointCloud(v).vertices)


def build() -> trimesh.Trimesh:
    outer = frustum(BOTTOM, TOP, HEIGHT)
    inner = frustum((BOTTOM[0] - 2 * WALL, BOTTOM[1] - 2 * WALL),
                    (TOP[0] - 2 * WALL, TOP[1] - 2 * WALL), HEIGHT)
    inner.apply_translation((0, 0, -0.01))
    shell = outer.difference(inner)

    plate = trimesh.creation.box(extents=PLATE)
    plate.apply_translation((0, 0, HEIGHT + PLATE[2] / 2))
    window = trimesh.creation.box(extents=(WINDOW[0], WINDOW[1], PLATE[2] * 3))
    window.apply_translation((0, 0, HEIGHT + PLATE[2] / 2))
    plate = plate.difference(window)

    notch = trimesh.creation.box(extents=(NOTCH[0], WALL * 6, NOTCH[1] * 2))
    notch.apply_translation((0, BOTTOM[1] / 2, 0))
    return shell.union(plate).difference(notch)


if __name__ == "__main__":
    mesh = build()
    out = Path(__file__).with_name("cone.stl")
    mesh.export(out)
    w, d, h = mesh.extents
    print(f"{out}  watertight={mesh.is_watertight}  size={w:.0f}x{d:.0f}x{h:.0f} mm  volume={mesh.volume / 1000:.0f} cm3")
