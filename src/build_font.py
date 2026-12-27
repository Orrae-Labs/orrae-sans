#!/usr/bin/env python3
"""Generate the deterministic Orrae Sans UFO source.

The caps-only system uses a shared modular geometry. Lowercase code points
intentionally map to uppercase glyphs.
"""

from __future__ import annotations

import math
import sys
import unicodedata
from pathlib import Path

from fontTools.agl import UV2AGL
from fontTools.pens.recordingPen import RecordingPen
from fontTools.pens.roundingPen import RoundingPen
from fontTools.pens.transformPen import TransformPen
from ufoLib2 import Font
from ufoLib2.objects import Anchor, Component


UPM = 1000
ASCENDER = 950
DESCENDER = -300
CAP = 700
STROKE = 112
THIN = 62
ROUND = 250
FIGURE = 760
VERSION_MAJOR = 1
VERSION_MINOR = 100
FAMILY = "Orrae Sans"
STYLE = "Regular"
PS_NAME = "OrraeSans-Regular"
COPYRIGHT = (
    "Copyright 2026 The Orrae Sans Project Authors "
    "(https://github.com/Orrae-Labs/orrae-sans)"
)
LICENSE = (
    "This Font Software is licensed under the SIL Open Font License, Version 1.1. "
    "This license is available with a FAQ at: https://openfontlicense.org"
)


def contour(pen, points):
    pen.moveTo(points[0])
    for point in points[1:]:
        pen.lineTo(point)
    pen.closePath()


def rect(pen, x0, y0, x1, y1):
    contour(pen, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)])


def round_rect(pen, x0, y0, x1, y1, radius, reverse=False):
    radius = min(radius, (x1 - x0) / 2, (y1 - y0) / 2)
    k = 0.5522847498307936
    commands = [
        ("M", (x0 + radius, y0)),
        ("L", (x1 - radius, y0)),
        ("C", (x1 - radius + k * radius, y0), (x1, y0 + radius - k * radius), (x1, y0 + radius)),
        ("L", (x1, y1 - radius)),
        ("C", (x1, y1 - radius + k * radius), (x1 - radius + k * radius, y1), (x1 - radius, y1)),
        ("L", (x0 + radius, y1)),
        ("C", (x0 + radius - k * radius, y1), (x0, y1 - radius + k * radius), (x0, y1 - radius)),
        ("L", (x0, y0 + radius)),
        ("C", (x0, y0 + radius - k * radius), (x0 + radius - k * radius, y0), (x0 + radius, y0)),
    ]
    if reverse:
        # Reversing the geometric command list by recording through a temporary
        # pen would be unnecessarily opaque. Draw the same rounded rectangle
        # counterclockwise explicitly so counters retain correct winding.
        pen.moveTo((x0 + radius, y0))
        pen.curveTo((x0 + radius - k * radius, y0), (x0, y0 + radius - k * radius), (x0, y0 + radius))
        pen.lineTo((x0, y1 - radius))
        pen.curveTo((x0, y1 - radius + k * radius), (x0 + radius - k * radius, y1), (x0 + radius, y1))
        pen.lineTo((x1 - radius, y1))
        pen.curveTo((x1 - radius + k * radius, y1), (x1, y1 - radius + k * radius), (x1, y1 - radius))
        pen.lineTo((x1, y0 + radius))
        pen.curveTo((x1, y0 + radius - k * radius), (x1 - radius + k * radius, y0), (x1 - radius, y0))
        pen.closePath()
        return
    for command in commands:
        if command[0] == "M":
            pen.moveTo(command[1])
        elif command[0] == "L":
            pen.lineTo(command[1])
        else:
            pen.curveTo(command[1], command[2], command[3])
    pen.closePath()


def stroke_line(pen, x0, y0, x1, y1, width=STROKE):
    dx = x1 - x0
    dy = y1 - y0
    length = math.hypot(dx, dy)
    nx = -dy / length * width / 2
    ny = dx / length * width / 2
    contour(
        pen,
        [
            (x0 - nx, y0 - ny),
            (x1 - nx, y1 - ny),
            (x1 + nx, y1 + ny),
            (x0 + nx, y0 + ny),
        ],
    )


def clipped_stroke_outline(x0, y0, x1, y1, width, max_y):
    """Return a stroked line polygon clipped below max_y, top-right first."""
    dx = x1 - x0
    dy = y1 - y0
    length = math.hypot(dx, dy)
    nx = -dy / length * width / 2
    ny = dx / length * width / 2
    polygon = [
        (x0 - nx, y0 - ny),
        (x1 - nx, y1 - ny),
        (x1 + nx, y1 + ny),
        (x0 + nx, y0 + ny),
    ]

    clipped = []
    for current, following in zip(polygon, polygon[1:] + polygon[:1]):
        current_inside = current[1] <= max_y
        following_inside = following[1] <= max_y
        if current_inside:
            clipped.append(current)
        if current_inside != following_inside:
            ratio = (max_y - current[1]) / (following[1] - current[1])
            clipped.append(
                (
                    current[0] + ratio * (following[0] - current[0]),
                    max_y,
                )
            )

    # Sutherland-Hodgman preserves the original polygon direction. Reverse it
    # so the outline splices into the bowl from the top-right attachment.
    return list(reversed(clipped))

def half_cut(run, rise, width=STROKE):
    """Half the length of a level cut across a stroke that runs along (run, rise)."""
    return width / 2 * math.hypot(run, rise) / abs(rise)


def fit_cut(span, rise, width=STROKE, cuts=2):
    """Half the level cut of a stroke that has to fit a horizontal span.

    The span holds the centre line's run and `cuts` half cuts: 2 when both of the
    stroke's ends lie inside the span, 1 when the span ends on one end's centre.
    """
    half = width / 2
    for _ in range(80):
        half = half_cut(span - cuts * half, rise, width)
    return half


def flat_stroke(pen, xa, ya, xb, yb, width=STROKE):
    """A straight stroke with both ends cut level, centred on (xa, ya) and (xb, yb).

    Every diagonal in the face ends this way, so it stands on the baseline and
    stops at the cap height like the stems beside it.
    """
    if ya > yb:
        xa, ya, xb, yb = xb, yb, xa, ya
    half = half_cut(xb - xa, yb - ya, width)
    contour(pen, [(xa - half, ya), (xa + half, ya), (xb + half, yb), (xb - half, yb)])
    return half


def path_stroke(pen, points, radii=None, width=STROKE, end_y=None):
    """Stroke a centre line of straight runs as one outline, drawn counterclockwise.

    radii gives the centre line's radius at each inner point; 0 is a sharp corner.
    Both ends are cut square, or the last one level at end_y.
    """
    count = len(points)
    radii = radii or [0] * (count - 2)
    half = width / 2
    dirs = []
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        length = math.hypot(x1 - x0, y1 - y0)
        dirs.append(((x1 - x0) / length, (y1 - y0) / length))

    sides = {}
    for side in (1, -1):  # 1 is the left of the direction of travel
        out = []
        ux, uy = dirs[0]
        out.append(("L", (points[0][0] - uy * half * side, points[0][1] + ux * half * side)))
        for index in range(1, count - 1):
            px, py = points[index]
            ux, uy = dirs[index - 1]
            vx, vy = dirs[index]
            cross = ux * vy - uy * vx
            dot = ux * vx + uy * vy
            rho = radii[index - 1]
            if rho == 0 or abs(cross) < 1e-9:
                scale = half * side / (1 + dot)
                out.append(("L", (px + (-uy - vy) * scale, py + (ux + vx) * scale)))
                continue
            turn = 1 if cross > 0 else -1
            theta = math.atan2(abs(cross), dot)
            tangent = rho * math.tan(theta / 2)
            tx, ty = px - ux * tangent, py - uy * tangent
            cx, cy = tx - uy * rho * turn, ty + ux * rho * turn
            radius = rho - half * side * turn
            if radius < 1e-6:
                out.append(("L", (cx, cy)))
                continue
            start = math.atan2(ty - cy, tx - cx)
            sweep = theta * turn
            steps = max(1, math.ceil(theta / (math.pi / 2) - 1e-9))
            out.append(("L", (cx + radius * math.cos(start), cy + radius * math.sin(start))))
            for step in range(steps):
                a0 = start + sweep * step / steps
                a1 = start + sweep * (step + 1) / steps
                k = 4 / 3 * math.tan((a1 - a0) / 4) * radius
                p0 = (cx + radius * math.cos(a0), cy + radius * math.sin(a0))
                p3 = (cx + radius * math.cos(a1), cy + radius * math.sin(a1))
                out.append((
                    "C",
                    (p0[0] - k * math.sin(a0), p0[1] + k * math.cos(a0)),
                    (p3[0] + k * math.sin(a1), p3[1] - k * math.cos(a1)),
                    p3,
                ))
        ux, uy = dirs[-1]
        last = (points[-1][0] - uy * half * side, points[-1][1] + ux * half * side)
        if end_y is not None:
            reach = (end_y - last[1]) / uy
            last = (last[0] + ux * reach, end_y)
        out.append(("L", last))
        sides[side] = out

    def near(a, b):
        return abs(a[0] - b[0]) < 1e-6 and abs(a[1] - b[1]) < 1e-6

    forward, back = sides[-1], sides[1]
    here = forward[0][1]
    pen.moveTo(here)
    for segment in forward[1:]:
        if segment[0] == "C":
            pen.curveTo(segment[1], segment[2], segment[3])
        elif not near(segment[1], here):
            pen.lineTo(segment[1])
        here = segment[-1]
    if not near(back[-1][-1], here):
        pen.lineTo(back[-1][-1])
    here = back[-1][-1]
    for index in range(len(back) - 1, 0, -1):
        segment = back[index]
        target = back[index - 1][-1]
        if segment[0] == "C":
            pen.curveTo(segment[2], segment[1], target)
        elif not near(target, here):
            pen.lineTo(target)
        here = target
    pen.closePath()


def rounded_bar(pen, x0, y0, x1, y1, radius=None):
    round_rect(pen, x0, y0, x1, y1, radius or min((x1 - x0), (y1 - y0)) / 2)


def open_bowl(
    pen, width, bottom=294, top=CAP, radius=180, stroke=STROKE,
    include_stem=False, leg_outline=None,
):
    """Draw an open-left C-shaped bowl as one contour."""
    inner_radius = radius - stroke
    center_x = width - radius

    def arc(center_y, arc_radius, start_degrees, end_degrees, steps=10):
        return [
            (
                center_x + arc_radius * math.cos(math.radians(angle)),
                center_y + arc_radius * math.sin(math.radians(angle)),
            )
            for angle in [
                start_degrees + (end_degrees - start_degrees) * index / steps
                for index in range(1, steps + 1)
            ]
        ]

    points = [(0, top), (center_x, top)]
    points.extend(arc(top - radius, radius, 90, 0))
    points.append((width, bottom + radius))
    points.extend(arc(bottom + radius, radius, 0, -90))
    if leg_outline:
        points.extend(leg_outline)
    if include_stem:
        points.extend(
            [
                (stroke, bottom),
                (stroke, 0),
                (0, 0),
                (0, bottom + stroke),
            ]
        )
    else:
        points.extend([(0, bottom), (0, bottom + stroke)])
    points.append((center_x, bottom + stroke))
    points.extend(arc(bottom + radius, inner_radius, -90, 0))
    points.append((width - stroke, top - radius))
    points.extend(arc(top - radius, inner_radius, 0, 90))
    points.append((0, top - stroke))
    contour(pen, points)


def draw_notdef(pen):
    round_rect(pen, 60, 0, 660, CAP, 70)
    round_rect(pen, 175, 115, 545, CAP - 115, 32, reverse=True)
    stroke_line(pen, 175, 115, 545, CAP - 115, 58)
    stroke_line(pen, 175, CAP - 115, 545, 115, 58)


def draw_o(pen, width=930):
    round_rect(pen, 0, 0, width, CAP, ROUND)
    round_rect(pen, STROKE, STROKE, width - STROKE, CAP - STROKE, ROUND - STROKE, reverse=True)


def draw_c(pen, width=790):
    r = ROUND
    ir = ROUND - STROKE
    x0 = 0
    x1 = width
    y0 = 0
    y1 = CAP
    k = 0.5522847498307936
    pen.moveTo((x1, y1))
    pen.lineTo((r, y1))
    pen.curveTo((r - k * r, y1), (x0, y1 - r + k * r), (x0, y1 - r))
    pen.lineTo((x0, r))
    pen.curveTo((x0, r - k * r), (r - k * r, y0), (r, y0))
    pen.lineTo((x1, y0))
    pen.lineTo((x1, STROKE))
    pen.lineTo((STROKE + ir, STROKE))
    pen.curveTo((STROKE + ir - k * ir, STROKE), (STROKE, STROKE + ir - k * ir), (STROKE, STROKE + ir))
    pen.lineTo((STROKE, CAP - STROKE - ir))
    pen.curveTo((STROKE, CAP - STROKE - ir + k * ir), (STROKE + ir - k * ir, CAP - STROKE), (STROKE + ir, CAP - STROKE))
    pen.lineTo((x1, CAP - STROKE))
    pen.closePath()


def draw_d(pen, width=820):
    r = ROUND
    ir = ROUND - STROKE
    k = 0.5522847498307936
    pen.moveTo((0, 0))
    pen.lineTo((width - r, 0))
    pen.curveTo((width - r + k * r, 0), (width, r - k * r), (width, r))
    pen.lineTo((width, CAP - r))
    pen.curveTo((width, CAP - r + k * r), (width - r + k * r, CAP), (width - r, CAP))
    pen.lineTo((0, CAP))
    pen.closePath()
    pen.moveTo((STROKE, STROKE))
    pen.lineTo((STROKE, CAP - STROKE))
    pen.lineTo((width - STROKE - ir, CAP - STROKE))
    pen.curveTo((width - STROKE - ir + k * ir, CAP - STROKE), (width - STROKE, CAP - STROKE - ir + k * ir), (width - STROKE, CAP - STROKE - ir))
    pen.lineTo((width - STROKE, STROKE + ir))
    pen.curveTo((width - STROKE, STROKE + ir - k * ir), (width - STROKE - ir + k * ir, STROKE), (width - STROKE - ir, STROKE))
    pen.closePath()


def draw_e(pen, width=745):
    # The floating cap is intentional, not a damaged connection.
    rect(pen, 0, CAP - STROKE, width, CAP)
    rect(pen, 0, 0, STROKE, 405)
    rect(pen, 0, 294, width - 70, 406)
    rect(pen, 0, 0, width, STROKE)


def draw_f(pen, width=720):
    rect(pen, 0, CAP - STROKE, width, CAP)
    rect(pen, 0, 0, STROKE, 405)
    rect(pen, 0, 294, width - 45, 406)


def draw_h(pen, width=790):
    rect(pen, 0, 0, STROKE, CAP)
    rect(pen, width - STROKE, 0, width, CAP)
    rect(pen, 0, 294, width, 406)


def draw_i(pen, width=STROKE):
    rect(pen, 0, 0, width, CAP)


def draw_j(pen, width=650):
    r = 170
    k = 0.5522847498307936
    pen.moveTo((width - STROKE, CAP))
    pen.lineTo((width, CAP))
    pen.lineTo((width, r))
    pen.curveTo((width, r - k * r), (width - r + k * r, 0), (width - r, 0))
    pen.lineTo((r, 0))
    pen.curveTo((r - k * r, 0), (0, r - k * r), (0, r))
    pen.lineTo((0, 245))
    pen.lineTo((STROKE, 245))
    pen.lineTo((STROKE, r))
    pen.curveTo((STROKE, r - k * (r - STROKE)), (r - k * (r - STROKE), STROKE), (r, STROKE))
    pen.lineTo((width - r, STROKE))
    pen.curveTo((width - r + k * (r - STROKE), STROKE), (width - STROKE, r - k * (r - STROKE)), (width - STROKE, r))
    pen.closePath()


def draw_k(pen, width=790):
    rect(pen, 0, 0, STROKE, CAP)
    # The two arms are one chevron; its point is hidden in the stem.
    tip = 20
    cut = 2 * fit_cut(width - tip, CAP / 2)
    contour(
        pen,
        [
            (tip, CAP / 2),
            (width - cut, 0),
            (width, 0),
            (tip + cut, CAP / 2),
            (width, CAP),
            (width - cut, CAP),
        ],
    )


def draw_l(pen, width=640):
    rect(pen, 0, 0, STROKE, CAP)
    rect(pen, 0, 0, width, STROKE)


def draw_m(pen, width=980):
    rect(pen, 0, 0, STROKE, CAP)
    rect(pen, width - STROKE, 0, width, CAP)
    vertex = 230
    half = fit_cut(width / 2, CAP - vertex, cuts=1)
    cut = 2 * half
    notch = CAP - (width / 2 - cut) / (width / 2 - half) * (CAP - vertex)
    contour(
        pen,
        [
            (0, CAP),
            (width / 2 - half, vertex),
            (width / 2 + half, vertex),
            (width, CAP),
            (width - cut, CAP),
            (width / 2, notch),
            (cut, CAP),
        ],
    )


def draw_n(pen, width=820):
    rect(pen, 0, 0, STROKE, CAP)
    rect(pen, width - STROKE, 0, width, CAP)
    half = fit_cut(width, CAP)
    flat_stroke(pen, half, CAP, width - half, 0)


def draw_p(pen, width=820):
    open_bowl(pen, width, include_stem=True)


def draw_q(pen, width=930):
    draw_o(pen, width)
    tail = 96
    half = fit_cut(width * 0.40 + 30, 270, tail, cuts=1)
    flat_stroke(pen, width * 0.60, 190, width + 30 - half, -80, tail)


def draw_r(pen, width=820):
    # Floating cap and half-height left stem. The leg stands level on the baseline.
    run, rise = 188, 305
    half = half_cut(run, rise)
    foot = width - 6 - half
    top = foot - 294 * run / rise
    leg_outline = [(top + half, 294), (foot + half, 0), (foot - half, 0), (top - half, 294)]
    open_bowl(pen, width, include_stem=True, leg_outline=leg_outline)


def draw_s(pen, width=760, radius=124):
    # Two of the P's bowls, one opening right and one opening left. The round
    # turns are what tell it from the five, whose upper turns are square.
    half = STROKE / 2
    path_stroke(
        pen,
        [
            (width, CAP - half),
            (half, CAP - half),
            (half, CAP / 2),
            (width - half, CAP / 2),
            (width - half, half),
            (0, half),
        ],
        [radius] * 4,
    )


def draw_t(pen, width=780):
    rect(pen, 0, CAP - STROKE, width, CAP)
    rect(pen, width / 2 - STROKE / 2, 0, width / 2 + STROKE / 2, CAP)


def draw_u(pen, width=820):
    r = 210
    k = 0.5522847498307936
    pen.moveTo((0, CAP))
    pen.lineTo((STROKE, CAP))
    pen.lineTo((STROKE, r))
    pen.curveTo((STROKE, r - k * (r - STROKE)), (r - k * (r - STROKE), STROKE), (r, STROKE))
    pen.lineTo((width - r, STROKE))
    pen.curveTo((width - r + k * (r - STROKE), STROKE), (width - STROKE, r - k * (r - STROKE)), (width - STROKE, r))
    pen.lineTo((width - STROKE, CAP))
    pen.lineTo((width, CAP))
    pen.lineTo((width, r))
    pen.curveTo((width, r - k * r), (width - r + k * r, 0), (width - r, 0))
    pen.lineTo((r, 0))
    pen.curveTo((r - k * r, 0), (0, r - k * r), (0, r))
    pen.closePath()


def draw_v(pen, width=900):
    foot = 64
    half = half_cut(width / 2 - foot, CAP)
    flat_stroke(pen, half, CAP, width / 2 - foot + half, 0)
    flat_stroke(pen, width - half, CAP, width / 2 + foot - half, 0)


def draw_w(pen, width=1160):
    apex = 470
    left, right = width * 0.27, width * 0.73
    outer = fit_cut(left, CAP, cuts=1)
    flat_stroke(pen, outer, CAP, left, 0)
    flat_stroke(pen, left, 0, width / 2, apex)
    flat_stroke(pen, width / 2, apex, right, 0)
    flat_stroke(pen, right, 0, width - outer, CAP)


def draw_x(pen, width=860):
    half = fit_cut(width, CAP)
    flat_stroke(pen, half, CAP, width - half, 0)
    flat_stroke(pen, width - half, CAP, half, 0)


def draw_y(pen, width=860):
    centre = width / 2
    half = STROKE / 2
    join = 300
    run, rise = centre - half, CAP - join
    cut = 2 * half_cut(run, rise)
    notch = CAP - (centre - cut) * rise / run
    contour(
        pen,
        [
            (centre - half, 0),
            (centre + half, 0),
            (centre + half, join),
            (width, CAP),
            (width - cut, CAP),
            (centre, notch),
            (cut, CAP),
            (0, CAP),
            (centre - half, join),
        ],
    )


def draw_z(pen, width=780):
    rect(pen, 0, CAP - STROKE, width, CAP)
    half = fit_cut(width, CAP)
    flat_stroke(pen, half, 0, width - half, CAP)
    rect(pen, 0, 0, width, STROKE)


def draw_a(pen, width=920):
    apex = 70
    run = width / 2 - apex
    half = half_cut(run, CAP)
    flat_stroke(pen, half, 0, width / 2 - apex + half, CAP)
    flat_stroke(pen, width - half, 0, width / 2 + apex - half, CAP)
    # The crossbar has the weight of every other stroke.
    bottom = 250
    left = 2 * half + bottom * run / CAP - 15
    rect(pen, left, bottom, width - left, bottom + STROKE)


def draw_b(pen, width=760):
    # One continuous silhouette avoids the seams produced by intersecting two
    # independently rounded bowls.
    pen.moveTo((0, 0))
    pen.lineTo((width - 130, 0))
    pen.curveTo((width - 50, 0), (width, 50), (width, 125))
    pen.lineTo((width, 240))
    pen.curveTo((width, 300), (width - 35, 330), (width - 92, 350))
    pen.curveTo((width - 35, 370), (width, 400), (width, 460))
    pen.lineTo((width, 575))
    pen.curveTo((width, 650), (width - 50, 700), (width - 130, 700))
    pen.lineTo((0, 700))
    pen.closePath()
    round_rect(pen, 130, 112, width - 120, 294, 34, reverse=True)
    round_rect(pen, 130, 406, width - 120, 588, 34, reverse=True)


def draw_g(pen, width=820):
    draw_c(pen, width)
    rect(pen, width * 0.52, 294, width, 406)
    rect(pen, width - STROKE, 0, width, 406)


def draw_zero(pen):
    draw_o(pen, FIGURE)
    stroke_line(pen, 215, 95, 545, 605, 62)


def draw_one(pen):
    centre = FIGURE / 2
    half = STROKE / 2
    rect(pen, centre - half, 0, centre + half, CAP)
    flag = fit_cut(236, 180, cuts=1)
    flat_stroke(pen, centre + half - 236, CAP - 180, centre + half - flag, CAP)
    rect(pen, centre - 255, 0, centre + 255, STROKE)


def draw_two(pen):
    width = FIGURE
    half = STROKE / 2
    knee = 410
    foot = fit_cut(width - half, knee, cuts=1)
    path_stroke(
        pen,
        [(0, CAP - half), (width - half, CAP - half), (width - half, knee), (foot, 0)],
        [124, 90],
        end_y=0,
    )
    rect(pen, 0, 0, width, STROKE)


def draw_three(pen):
    width = FIGURE
    half = STROKE / 2
    path_stroke(
        pen,
        [(0, CAP - half), (width - half, CAP - half), (width - half, CAP / 2), (230, CAP / 2)],
        [124, 124],
    )
    path_stroke(
        pen,
        [(230, CAP / 2), (width - half, CAP / 2), (width - half, half), (0, half)],
        [124, 124],
    )


def draw_four(pen):
    width = FIGURE
    stem = width - 68
    bar = 240
    half = fit_cut(stem, CAP - bar)
    flat_stroke(pen, half, bar, stem - half, CAP)
    rect(pen, 0, bar, width, bar + STROKE)
    rect(pen, stem - STROKE, 0, stem, CAP)


def draw_five(pen):
    width = FIGURE
    half = STROKE / 2
    path_stroke(
        pen,
        [
            (width - 40, CAP - half),
            (half, CAP - half),
            (half, CAP / 2),
            (width - half, CAP / 2),
            (width - half, half),
            (0, half),
        ],
        [0, 0, 124, 124],
    )


def draw_six(pen):
    width = FIGURE
    half = STROKE / 2
    path_stroke(
        pen,
        [
            (width, CAP - half),
            (half, CAP - half),
            (half, half),
            (width - half, half),
            (width - half, CAP / 2),
            (half, CAP / 2),
        ],
        [ROUND - half, ROUND - half, 124, 124],
    )


def draw_seven(pen):
    width = FIGURE
    foot = 250
    rect(pen, 0, CAP - STROKE, width, CAP)
    half = fit_cut(width - foot, CAP, cuts=1)
    flat_stroke(pen, foot, 0, width - half, CAP)


def draw_eight(pen):
    width = FIGURE
    round_rect(pen, 0, 0, width, CAP, 175)
    round_rect(pen, STROKE, STROKE, width - STROKE, CAP / 2 - THIN / 2, 68, reverse=True)
    round_rect(pen, STROKE, CAP / 2 + THIN / 2, width - STROKE, CAP - STROKE, 68, reverse=True)


def draw_nine(pen):
    # The six, turned half way round.
    draw_six(TransformPen(pen, (-1, 0, 0, -1, FIGURE, CAP)))


LETTER_DRAWERS = {
    "A": draw_a,
    "B": draw_b,
    "C": draw_c,
    "D": draw_d,
    "E": draw_e,
    "F": draw_f,
    "G": draw_g,
    "H": draw_h,
    "I": draw_i,
    "J": draw_j,
    "K": draw_k,
    "L": draw_l,
    "M": draw_m,
    "N": draw_n,
    "O": draw_o,
    "P": draw_p,
    "Q": draw_q,
    "R": draw_r,
    "S": draw_s,
    "T": draw_t,
    "U": draw_u,
    "V": draw_v,
    "W": draw_w,
    "X": draw_x,
    "Y": draw_y,
    "Z": draw_z,
}

LETTER_WIDTHS = {
    "A": 920,
    "B": 760,
    "C": 790,
    "D": 820,
    "E": 745,
    "F": 720,
    "G": 820,
    "H": 790,
    "I": 112,
    "J": 650,
    "K": 790,
    "L": 640,
    "M": 980,
    "N": 820,
    "O": 930,
    "P": 820,
    "Q": 930,
    "R": 820,
    "S": 760,
    "T": 780,
    "U": 820,
    "V": 900,
    "W": 1160,
    "X": 860,
    "Y": 860,
    "Z": 780,
}

DIGIT_DRAWERS = {
    "zero": draw_zero,
    "one": draw_one,
    "two": draw_two,
    "three": draw_three,
    "four": draw_four,
    "five": draw_five,
    "six": draw_six,
    "seven": draw_seven,
    "eight": draw_eight,
    "nine": draw_nine,
}

# Every figure is drawn in the same box, so columns of figures line up.
DIGIT_WIDTHS = {name: FIGURE for name in DIGIT_DRAWERS}


def draw_quote(pen, double=False, low=False):
    y0 = 40 if low else 510
    y1 = 235 if low else CAP
    rounded_bar(pen, 0, y0, 72, y1, 32)
    stroke_line(pen, 42, y0 + 40, 2, y0 - 55, 34)
    if double:
        rounded_bar(pen, 150, y0, 222, y1, 32)
        stroke_line(pen, 192, y0 + 40, 152, y0 - 55, 34)


def draw_bracket(pen, right=False):
    x = 230 if right else 0
    rect(pen, x, 0, x + 70, CAP)
    rect(pen, 0, CAP - 70, 300, CAP)
    rect(pen, 0, 0, 300, 70)


def draw_brace(pen, right=False):
    target = TransformPen(pen, (-1, 0, 0, 1, 300, 0)) if right else pen
    rect(target, 80, 0, 150, CAP)
    rect(target, 80, CAP - 70, 300, CAP)
    rect(target, 80, 0, 300, 70)
    rect(target, 0, 315, 150, 385)


def draw_chevron(pen, right=False, double=False):
    starts = [0, 210] if double else [0]
    for start in starts:
        if right:
            stroke_line(pen, start + 15, 630, start + 240, 350, 72)
            stroke_line(pen, start + 240, 350, start + 15, 70, 72)
        else:
            stroke_line(pen, start + 240, 630, start + 15, 350, 72)
            stroke_line(pen, start + 15, 350, start + 240, 70, 72)


def draw_ring_outline(pen, diameter=250, stroke=62, y=225):
    round_rect(pen, 0, y, diameter, y + diameter, diameter / 2)
    round_rect(
        pen,
        stroke,
        y + stroke,
        diameter - stroke,
        y + diameter - stroke,
        diameter / 2 - stroke,
        reverse=True,
    )


def draw_percent(pen):
    draw_ring_outline(pen, 220, 55, 465)
    draw_ring_outline(TransformPen(pen, (1, 0, 0, 1, 430, -465)), 220, 55, 465)
    stroke_line(pen, 125, 35, 535, 665, 70)


def draw_ampersand(pen):
    # The "et" form: a round E with a short upright through the end of its bar.
    half = STROKE / 2
    path_stroke(
        pen,
        [(520, CAP - half), (90 + half, CAP - half), (90 + half, CAP / 2), (420, CAP / 2)],
        [124, 124],
    )
    path_stroke(
        pen,
        [(420, CAP / 2), (half, CAP / 2), (half, half), (604, half)],
        [124, 124],
    )
    rect(pen, 300, CAP / 2 - half, 720, CAP / 2 + half)
    rect(pen, 548, 0, 660, 470)


def draw_at(pen):
    round_rect(pen, 0, -35, 850, CAP, 250)
    round_rect(pen, STROKE, 77, 738, CAP - STROKE, 140, reverse=True)
    draw_o(TransformPen(pen, (0.55, 0, 0, 0.55, 282, 155)), 650)
    rounded_bar(pen, 630, 160, 742, 475, 50)


def draw_hash(pen):
    stroke_line(pen, 210, -25, 310, 725, 70)
    stroke_line(pen, 510, -25, 610, 725, 70)
    rect(pen, 65, 205, 735, 285)
    rect(pen, 85, 440, 755, 520)


def draw_asterisk(pen):
    stroke_line(pen, 300, 125, 300, 620, 70)
    stroke_line(pen, 85, 250, 515, 495, 70)
    stroke_line(pen, 515, 250, 85, 495, 70)


def draw_currency(pen, kind):
    if kind == "dollar":
        draw_s(pen, 620)
        rect(pen, 281, -80, 339, 780)
    elif kind == "cent":
        draw_c(pen, 620)
        rect(pen, 306, -80, 364, 780)
    elif kind == "pound":
        rounded_bar(pen, 115, 0, 700, STROKE, 45)
        rounded_bar(pen, 95, 285, 585, 385, 45)
        stroke_line(pen, 245, 30, 350, 610, 100)
        rounded_bar(pen, 295, 588, 650, CAP, 50)
    elif kind == "yen":
        draw_y(pen, 720)
        rect(pen, 130, 235, 590, 305)
        rect(pen, 160, 375, 560, 445)
    elif kind == "euro":
        draw_c(pen, 730)
        rect(pen, 0, 225, 570, 305)
        rect(pen, 0, 395, 570, 475)


def draw_section(pen):
    draw_s(TransformPen(pen, (0.82, 0, 0, 0.82, 55, 145)), 760)
    draw_s(TransformPen(pen, (0.82, 0, 0, 0.82, 55, -145)), 760)


def draw_pilcrow(pen):
    round_rect(pen, 0, 280, 650, CAP, 190)
    round_rect(pen, 112, 392, 430, 588, 65, reverse=True)
    rect(pen, 430, 0, 542, CAP)
    rect(pen, 255, 0, 367, 390)


def draw_copyright_like(pen, letter):
    draw_ring_outline(pen, 700, 78, 0)
    drawer = draw_c if letter == "C" else draw_r
    inner_width = 430 if letter == "C" else 450
    drawer(TransformPen(pen, (0.56, 0, 0, 0.56, 145, 155)), inner_width)


def draw_trademark(pen):
    draw_t(TransformPen(pen, (0.6, 0, 0, 0.6, 0, 280)), 600)
    draw_m(TransformPen(pen, (0.55, 0, 0, 0.55, 430, 280)), 850)


def draw_math_cross(pen):
    stroke_line(pen, 70, 90, 550, 610, 82)
    stroke_line(pen, 550, 90, 70, 610, 82)


def draw_divide(pen):
    rect(pen, 0, 310, 620, 390)
    round_rect(pen, 260, 520, 360, 620, 30)
    round_rect(pen, 260, 80, 360, 180, 30)


def draw_question(pen, inverted=False):
    target = TransformPen(pen, (1, 0, 0, -1 if inverted else 1, 0, CAP if inverted else 0))
    half = STROKE / 2
    path_stroke(
        target,
        [(0, CAP - half), (510 - half, CAP - half), (510 - half, CAP / 2), (261, CAP / 2), (261, 180)],
        [124, 124, half],
    )
    round_rect(target, 205, 0, 317, STROKE, 28)


def draw_exclam(pen, inverted=False):
    target = TransformPen(pen, (1, 0, 0, -1 if inverted else 1, 0, CAP if inverted else 0))
    rect(target, 0, 180, STROKE, CAP)
    round_rect(target, 0, 0, STROKE, STROKE, 28)


def draw_generic_symbol(pen, cp):
    # Remaining symbols use a restrained, legible construction from the same
    # stroke vocabulary as the alphabet.
    if cp == 0x00B0:
        draw_ring_outline(pen, 250, 62, 420)
    elif cp == 0x00B7:
        round_rect(pen, 0, 294, STROKE, 406, 28)
    elif cp == 0x2022:
        round_rect(pen, 0, 235, 230, 465, 115)
    elif cp == 0x2026:
        for x in (0, 210, 420):
            round_rect(pen, x, 0, x + STROKE, STROKE, 28)
    else:
        draw_ring_outline(pen, 360, 70, 170)


def draw_dotted_circle(pen):
    for angle in range(0, 360, 45):
        radians = math.radians(angle)
        x = 300 + 225 * math.cos(radians)
        y = 350 + 225 * math.sin(radians)
        round_rect(pen, x - 42, y - 42, x + 42, y + 42, 30)


COMBINING_MARK_NAMES = {
    0x0300: "gravecomb",
    0x0301: "acutecomb",
    0x0302: "circumflexcomb",
    0x0303: "tildecomb",
    0x0304: "macroncomb",
    0x0306: "brevecomb",
    0x0307: "dotaccentcomb",
    0x0308: "dieresiscomb",
    0x030A: "ringcomb",
    0x030B: "hungarumlautcomb",
    0x030C: "caroncomb",
    0x0326: "commaaccentcomb",
    0x0327: "cedillacomb",
    0x0328: "ogonekcomb",
}

SPACING_TO_COMBINING = {
    0x0060: 0x0300,
    0x00A8: 0x0308,
    0x00AF: 0x0304,
    0x00B4: 0x0301,
    0x00B8: 0x0327,
    0x02C6: 0x0302,
    0x02C7: 0x030C,
    0x02D8: 0x0306,
    0x02D9: 0x0307,
    0x02DA: 0x030A,
    0x02DB: 0x0328,
    0x02DC: 0x0303,
    0x02DD: 0x030B,
}


def draw_mark(pen, cp):
    if cp == 0x0300:
        stroke_line(pen, -125, 895, 60, 750, 58)
    elif cp == 0x0301:
        stroke_line(pen, -60, 750, 125, 895, 58)
    elif cp == 0x0302:
        stroke_line(pen, -150, 765, 0, 900, 52)
        stroke_line(pen, 0, 900, 150, 765, 52)
    elif cp == 0x0303:
        stroke_line(pen, -175, 795, -55, 865, 48)
        stroke_line(pen, -55, 865, 55, 795, 48)
        stroke_line(pen, 55, 795, 175, 865, 48)
    elif cp == 0x0304:
        rounded_bar(pen, -175, 805, 175, 865, 25)
    elif cp == 0x0306:
        pen.moveTo((-175, 885))
        pen.curveTo((-130, 735), (130, 735), (175, 885))
        pen.lineTo((115, 900))
        pen.curveTo((75, 810), (-75, 810), (-115, 900))
        pen.closePath()
    elif cp == 0x0307:
        round_rect(pen, -55, 790, 55, 900, 35)
    elif cp == 0x0308:
        round_rect(pen, -150, 790, -50, 890, 32)
        round_rect(pen, 50, 790, 150, 890, 32)
    elif cp == 0x030A:
        round_rect(pen, -100, 755, 100, 955, 100)
        round_rect(pen, -42, 813, 42, 897, 42, reverse=True)
    elif cp == 0x030B:
        stroke_line(pen, -170, 750, -25, 895, 50)
        stroke_line(pen, 25, 750, 170, 895, 50)
    elif cp == 0x030C:
        stroke_line(pen, -150, 895, 0, 760, 52)
        stroke_line(pen, 0, 760, 150, 895, 52)
    elif cp in {0x0326, 0x0327}:
        stroke_line(pen, 45, -45, -45, -205, 54)
        rounded_bar(pen, -45, -205, 70, -145, 25)
    elif cp == 0x0328:
        stroke_line(pen, 45, -15, -45, -165, 54)
        rounded_bar(pen, -45, -205, 85, -145, 25)


CORE_CODEPOINTS = {
    0x0024,0x0025,0x0026,0x002B,0x003C,0x003D,0x003E,0x0040,0x005E,0x007C,0x007E,0x00A2,
    0x00A3,0x00A5,0x00A7,0x00A9,0x00AE,0x00B0,0x00B6,0x00D7,0x00F7,0x20AC,0x2122,0x2212,
    0x0020,0x00A0,0x0021,0x0022,0x0023,0x0027,0x0028,0x0029,0x002A,0x002C,0x002D,0x002E,
    0x002F,0x003A,0x003B,0x003F,0x005B,0x005C,0x005D,0x005F,0x007B,0x007D,0x00A1,0x00AB,
    0x00B7,0x00BB,0x00BF,0x2013,0x2014,0x2018,0x2019,0x201A,0x201C,0x201D,0x201E,0x2022,
    0x2026,0x2039,0x203A,0x0030,0x0031,0x0032,0x0033,0x0034,0x0035,0x0036,0x0037,0x0038,
    0x0039,0x0060,0x00A8,0x00AF,0x00B4,0x00B8,0x02C6,0x02C7,0x02D8,0x02D9,0x02DA,0x02DB,
    0x02DC,0x02DD,0x0300,0x0301,0x0302,0x0303,0x0304,0x0306,0x0307,0x0308,0x030A,0x030B,
    0x030C,0x0326,0x0327,0x0328,0x0041,0x0042,0x0043,0x0044,0x0045,0x0046,0x0047,0x0048,
    0x0049,0x004A,0x004B,0x004C,0x004D,0x004E,0x004F,0x0050,0x0051,0x0052,0x0053,0x0054,
    0x0055,0x0056,0x0057,0x0058,0x0059,0x005A,0x0061,0x0062,0x0063,0x0064,0x0065,0x0066,
    0x0067,0x0068,0x0069,0x006A,0x006B,0x006C,0x006D,0x006E,0x006F,0x0070,0x0071,0x0072,
    0x0073,0x0074,0x0075,0x0076,0x0077,0x0078,0x0079,0x007A,0x00AA,0x00BA,0x00C0,0x00C1,
    0x00C2,0x00C3,0x00C4,0x00C5,0x00C6,0x00C7,0x00C8,0x00C9,0x00CA,0x00CB,0x00CC,0x00CD,
    0x00CE,0x00CF,0x00D0,0x00D1,0x00D2,0x00D3,0x00D4,0x00D5,0x00D6,0x00D8,0x00D9,0x00DA,
    0x00DB,0x00DC,0x00DD,0x00DE,0x00DF,0x00E0,0x00E1,0x00E2,0x00E3,0x00E4,0x00E5,0x00E6,
    0x00E7,0x00E8,0x00E9,0x00EA,0x00EB,0x00EC,0x00ED,0x00EE,0x00EF,0x00F0,0x00F1,0x00F2,
    0x00F3,0x00F4,0x00F5,0x00F6,0x00F8,0x00F9,0x00FA,0x00FB,0x00FC,0x00FD,0x00FE,0x00FF,
    0x0100,0x0101,0x0102,0x0103,0x0104,0x0105,0x0106,0x0107,0x010A,0x010B,0x010C,0x010D,
    0x010E,0x010F,0x0110,0x0111,0x0112,0x0113,0x0116,0x0117,0x0118,0x0119,0x011A,0x011B,
    0x011E,0x011F,0x0120,0x0121,0x0122,0x0123,0x0126,0x0127,0x012A,0x012B,0x012E,0x012F,
    0x0130,0x0131,0x0136,0x0137,0x0139,0x013A,0x013B,0x013C,0x013D,0x013E,0x0141,0x0142,
    0x0143,0x0144,0x0145,0x0146,0x0147,0x0148,0x0150,0x0151,0x0152,0x0153,0x0154,0x0155,
    0x0158,0x0159,0x015A,0x015B,0x015E,0x015F,0x0160,0x0161,0x0164,0x0165,0x016A,0x016B,
    0x016E,0x016F,0x0170,0x0171,0x0172,0x0173,0x0174,0x0175,0x0176,0x0177,0x0178,0x0179,
    0x017A,0x017B,0x017C,0x017D,0x017E,0x0218,0x0219,0x021A,0x021B,0x0237,0x1E80,0x1E81,
    0x1E82,0x1E83,0x1E84,0x1E85,0x1E9E,0x1EF2,0x1EF3,
}


def punctuation():
    return {
        "period": (lambda p: round_rect(p, 0, 0, STROKE, STROKE, 28), 112),
        "comma": (lambda p: (round_rect(p, 0, 0, STROKE, STROKE, 28), stroke_line(p, 70, 35, 5, -135, 48)), 125),
        "colon": (lambda p: (round_rect(p, 0, 80, STROKE, 192, 28), round_rect(p, 0, 508, STROKE, 620, 28)), 112),
        "semicolon": (lambda p: (round_rect(p, 0, 80, STROKE, 192, 28), round_rect(p, 0, 508, STROKE, 620, 28), stroke_line(p, 70, 115, 5, -55, 48)), 125),
        "hyphen": (lambda p: rect(p, 0, 294, 430, 406), 430),
        "underscore": (lambda p: rect(p, 0, -90, 620, -28), 620),
        "slash": (lambda p: stroke_line(p, 0, -60, 460, 760, 76), 460),
        "backslash": (lambda p: stroke_line(p, 0, 760, 460, -60, 76), 460),
        "plus": (lambda p: (rect(p, 0, 294, 620, 406), rect(p, 254, 40, 366, 660)), 620),
        "equal": (lambda p: (rect(p, 0, 205, 620, 317), rect(p, 0, 423, 620, 535)), 620),
        "parenleft": (lambda p: (stroke_line(p, 260, CAP, 70, CAP / 2, 78), stroke_line(p, 70, CAP / 2, 260, 0, 78)), 330),
        "parenright": (lambda p: (stroke_line(p, 70, CAP, 260, CAP / 2, 78), stroke_line(p, 260, CAP / 2, 70, 0, 78)), 330),
        "exclam": (lambda p: (rect(p, 0, 180, STROKE, CAP), round_rect(p, 0, 0, STROKE, STROKE, 28)), 112),
        "question": (lambda p: (rounded_bar(p, 0, CAP - STROKE, 510, CAP, STROKE / 2), rounded_bar(p, 398, 380, 510, CAP, STROKE / 2), stroke_line(p, 454, 410, 250, 255, 86), rect(p, 205, 180, 317, 290), round_rect(p, 205, 0, 317, STROKE, 28)), 510),
    }

# Spacing. A straight stem has SIDE on each side. A side that is round, slanted or
# open gets less, by how much white it already holds within DEPTH of its edge.
SIDE = 88
DEPTH = 100
EASE = 0.8
MIN_SIDE = 24
ROWS = [13 + 26 * index for index in range(27)]

# Kerning. Pairs are measured as drawn: the white between two glyphs, row by row,
# counted no deeper than GAP_CAP, is brought toward the white between two stems,
# and never closer than MIN_GAP at the nearest point. Only sides that slant or
# overhang are kerned; a counter that opens sideways (C, E, G) is the glyph's own
# white, and the side bearing has already answered for it.
GAP_CAP = 300
MIN_GAP = 90
KERN_EASE = 0.8
KERN_LIMITS = (-260, 40)
KERN_DROP = 14
KERN_STEP = 2
OPEN_RIGHT = set("AFKLPRTVWXYZ")
OPEN_LEFT = set("AJTVWXYZ")
# A pair with a straight stem on either facing side keeps its side bearings.
STEM_RIGHT = set("HIJMNU")
STEM_LEFT = set("BDEFHIKLMNPRU")
# E, F, P and R have a stem on the left that stops short of the floating cap. The
# gap above it is small and is theirs, so it takes only a little off the bearing.
SHORT_STEM_LEFT = {"E": 80, "F": 80, "P": 80, "R": 80, "Thorn": 80}
MARK_KERN = ("period", "comma", "hyphen", "endash", "emdash", "colon", "semicolon",
             "quotesingle", "quotedbl", "quoteleft", "quoteright", "quotedblleft", "quotedblright")
MARK_LIMITS = (-160, 40)


def profile(draw, width):
    """Per row, the white from the glyph's left and right box edges to its ink."""
    recording = RecordingPen()
    draw(recording)
    edges = []
    start = here = None
    for operator, operands in recording.value:
        if operator == "moveTo":
            start = here = operands[0]
        elif operator == "lineTo":
            edges.append((here, operands[0]))
            here = operands[0]
        elif operator == "curveTo":
            p0, (p1, p2, p3) = here, operands
            previous = p0
            for step in range(1, 13):
                t = step / 12
                a, b, c, d = (1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t ** 3
                point = (
                    a * p0[0] + b * p1[0] + c * p2[0] + d * p3[0],
                    a * p0[1] + b * p1[1] + c * p2[1] + d * p3[1],
                )
                edges.append((previous, point))
                previous = point
            here = p3
        elif operator in {"closePath", "endPath"}:
            if here != start:
                edges.append((here, start))
    left, right = [], []
    for row in ROWS:
        crossings = [
            x0 + (row - y0) * (x1 - x0) / (y1 - y0)
            for (x0, y0), (x1, y1) in edges
            if (y0 <= row < y1) or (y1 <= row < y0)
        ]
        left.append(min(crossings) if crossings else None)
        right.append(width - max(crossings) if crossings else None)
    return left, right


def bearing(white):
    held = sum(DEPTH if value is None else min(DEPTH, value) for value in white) / len(white)
    return max(MIN_SIDE, 2 * round((SIDE - EASE * held) / 2))


def kern_between(right_white, left_white, limits=KERN_LIMITS):
    """The kern for a pair, from the left glyph's right side and the right glyph's left side.

    Both lists already include the side bearings.
    """
    gaps = [
        None if a is None or b is None else a + b
        for a, b in zip(right_white, left_white)
    ]
    real = [gap for gap in gaps if gap is not None]
    if not real:
        return 0

    def white(kern):
        return sum(GAP_CAP if gap is None else min(GAP_CAP, gap + kern) for gap in gaps) / len(gaps)

    low, high = -700.0, 300.0
    if white(low) >= 2 * SIDE:
        kern = low
    elif white(high) <= 2 * SIDE:
        kern = high
    else:
        for _ in range(40):
            middle = (low + high) / 2
            if white(middle) < 2 * SIDE:
                low = middle
            else:
                high = middle
        kern = (low + high) / 2
    kern = max(kern, MIN_GAP - min(real))
    kern = max(limits[0], min(limits[1], kern * KERN_EASE))
    kern = KERN_STEP * round(kern / KERN_STEP)
    return 0 if abs(kern) < KERN_DROP else kern


def glyph_name(cp):
    return UV2AGL.get(cp) or f"uni{cp:04X}"


def add_anchor(glyph, name, x, y):
    glyph.anchors.append(Anchor(x=x, y=y, name=name))


def add_outline(font, name, unicodes, draw, design_width, side=SIDE, anchors=False):
    """Add a drawn glyph. side is one bearing for both sides, or (left, right)."""
    left, right = side if isinstance(side, tuple) else (side, side)
    glyph = font.newGlyph(name)
    glyph.width = round(design_width + left + right)
    glyph.unicodes = list(unicodes)
    # Whole units only: the outlines are then the same on every machine that
    # builds them, and are what the compiled fonts hold anyway.
    draw(TransformPen(RoundingPen(glyph.getPen()), (1, 0, 0, 1, left, 0)))
    if anchors:
        centre = round(left + design_width / 2)
        add_anchor(glyph, "top", centre, CAP)
        add_anchor(glyph, "bottom", centre, 0)
    return glyph


def add_components(font, name, unicodes, width, components, top_y=CAP, centre=None):
    glyph = font.newGlyph(name)
    glyph.width = width
    glyph.unicodes = list(unicodes)
    for base, transform in components:
        glyph.components.append(Component(base, transformation=transform))
    centre = width / 2 if centre is None else centre
    add_anchor(glyph, "top", centre, top_y)
    add_anchor(glyph, "bottom", centre, 0)
    return glyph


def draw_ae(pen):
    draw_a(pen, 900)
    rect(pen, 510, CAP - STROKE, 1120, CAP)
    rect(pen, 510, 294, 1050, 406)
    rect(pen, 510, 0, 1120, STROKE)


def draw_oe(pen):
    draw_o(pen, 840)
    rect(pen, 505, CAP - STROKE, 1120, CAP)
    rect(pen, 505, 294, 1050, 406)
    rect(pen, 505, 0, 1120, STROKE)


def draw_eth(pen):
    draw_d(pen, 820)
    rect(pen, -45, 294, 500, 406)


def draw_oslash(pen):
    draw_o(pen, 930)
    stroke_line(pen, 95, -45, 835, 745, 78)


def draw_hbar(pen):
    draw_h(pen, 790)
    rect(pen, -45, 480, 835, 560)


def draw_lslash(pen):
    draw_l(pen, 640)
    stroke_line(pen, -20, 190, 520, 510, 78)


def symbol_drawers():
    existing = punctuation()
    symbols = {
        0x0021: ("exclam", 112, lambda p: draw_exclam(p)),
        0x0022: ("quotedbl", 222, lambda p: draw_quote(p, double=True)),
        0x0023: ("numbersign", 800, draw_hash),
        0x0024: ("dollar", 620, lambda p: draw_currency(p, "dollar")),
        0x0025: ("percent", 650, draw_percent),
        0x0026: ("ampersand", 720, draw_ampersand),
        0x0027: ("quotesingle", 72, draw_quote),
        0x0028: ("parenleft", existing["parenleft"][1], existing["parenleft"][0]),
        0x0029: ("parenright", existing["parenright"][1], existing["parenright"][0]),
        0x002A: ("asterisk", 600, draw_asterisk),
        0x002B: ("plus", existing["plus"][1], existing["plus"][0]),
        0x002C: ("comma", existing["comma"][1], existing["comma"][0]),
        0x002D: ("hyphen", existing["hyphen"][1], existing["hyphen"][0]),
        0x002E: ("period", existing["period"][1], existing["period"][0]),
        0x002F: ("slash", existing["slash"][1], existing["slash"][0]),
        0x003A: ("colon", existing["colon"][1], existing["colon"][0]),
        0x003B: ("semicolon", existing["semicolon"][1], existing["semicolon"][0]),
        0x003C: ("less", 620, lambda p: draw_chevron(TransformPen(p, (1, 0, 0, 1, 170, 0)))),
        0x003D: ("equal", existing["equal"][1], existing["equal"][0]),
        0x003E: ("greater", 620, lambda p: draw_chevron(TransformPen(p, (1, 0, 0, 1, 170, 0)), right=True)),
        0x003F: ("question", 510, lambda p: draw_question(p)),
        0x0040: ("at", 850, draw_at),
        0x005B: ("bracketleft", 300, draw_bracket),
        0x005C: ("backslash", existing["backslash"][1], existing["backslash"][0]),
        0x005D: ("bracketright", 300, lambda p: draw_bracket(p, right=True)),
        0x005F: ("underscore", existing["underscore"][1], existing["underscore"][0]),
        0x007B: ("braceleft", 300, draw_brace),
        0x007C: ("bar", 112, lambda p: rect(p, 0, -90, STROKE, 790)),
        0x007D: ("braceright", 300, lambda p: draw_brace(p, right=True)),
        0x00A1: ("exclamdown", 112, lambda p: draw_exclam(p, inverted=True)),
        0x00A2: ("cent", 620, lambda p: draw_currency(p, "cent")),
        0x00A3: ("sterling", 700, lambda p: draw_currency(p, "pound")),
        0x00A5: ("yen", 720, lambda p: draw_currency(p, "yen")),
        0x00A7: ("section", 730, draw_section),
        0x00A9: ("copyright", 700, lambda p: draw_copyright_like(p, "C")),
        0x00AB: ("guillemotleft", 490, lambda p: draw_chevron(p, double=True)),
        0x00AE: ("registered", 700, lambda p: draw_copyright_like(p, "R")),
        0x00B0: ("degree", 250, lambda p: draw_generic_symbol(p, 0x00B0)),
        0x00B6: ("paragraph", 650, draw_pilcrow),
        0x00B7: ("periodcentered", 112, lambda p: draw_generic_symbol(p, 0x00B7)),
        0x00BB: ("guillemotright", 490, lambda p: draw_chevron(p, right=True, double=True)),
        0x00BF: ("questiondown", 510, lambda p: draw_question(p, inverted=True)),
        0x00D7: ("multiply", 620, draw_math_cross),
        0x00F7: ("divide", 620, draw_divide),
        0x2013: ("endash", 650, lambda p: rect(p, 0, 310, 650, 390)),
        0x2014: ("emdash", 1000, lambda p: rect(p, 0, 310, 1000, 390)),
        0x2018: ("quoteleft", 72, draw_quote),
        0x2019: ("quoteright", 72, draw_quote),
        0x201A: ("quotesinglbase", 72, lambda p: draw_quote(p, low=True)),
        0x201C: ("quotedblleft", 222, lambda p: draw_quote(p, double=True)),
        0x201D: ("quotedblright", 222, lambda p: draw_quote(p, double=True)),
        0x201E: ("quotedblbase", 222, lambda p: draw_quote(p, double=True, low=True)),
        0x2022: ("bullet", 230, lambda p: draw_generic_symbol(p, 0x2022)),
        0x2026: ("ellipsis", 532, lambda p: draw_generic_symbol(p, 0x2026)),
        0x2039: ("guilsinglleft", 280, lambda p: draw_chevron(p)),
        0x203A: ("guilsinglright", 280, lambda p: draw_chevron(p, right=True)),
        0x20AC: ("Euro", 730, lambda p: draw_currency(p, "euro")),
        0x2122: ("trademark", 900, draw_trademark),
        0x2212: ("minus", 620, lambda p: rect(p, 0, 310, 620, 390)),
    }
    return symbols


def configure_info(font):
    info = font.info
    info.familyName = FAMILY
    info.styleName = STYLE
    info.styleMapFamilyName = FAMILY
    info.styleMapStyleName = "regular"
    info.unitsPerEm = UPM
    info.ascender = ASCENDER
    info.descender = DESCENDER
    info.capHeight = CAP
    info.xHeight = CAP
    info.versionMajor = VERSION_MAJOR
    info.versionMinor = VERSION_MINOR
    info.copyright = COPYRIGHT
    info.openTypeHeadCreated = "2026/08/26 00:00:00"
    info.openTypeHeadLowestRecPPEM = 8
    info.openTypeHheaAscender = ASCENDER
    info.openTypeHheaDescender = DESCENDER
    info.openTypeHheaLineGap = 0
    info.openTypeNameDescription = "A wide caps-only display typeface."
    info.openTypeNameDesigner = "TJ Challstrom"
    info.openTypeNameDesignerURL = "https://github.com/Orrae-Labs/orrae-sans"
    info.openTypeNameManufacturer = "Orrae Labs LLC"
    info.openTypeNameManufacturerURL = "https://orrae.com"
    info.openTypeNameLicense = LICENSE
    info.openTypeNameLicenseURL = "https://openfontlicense.org"
    info.openTypeNameUniqueID = "1.100;NONE;OrraeSans-Regular"
    info.openTypeNameVersion = "Version 1.100"
    info.openTypeOS2CodePageRanges = [0]
    # Bit 6 (Regular) is derived from styleMapStyleName by the compiler.
    info.openTypeOS2Selection = [7]
    info.openTypeOS2Type = []
    info.openTypeOS2TypoAscender = ASCENDER
    info.openTypeOS2TypoDescender = DESCENDER
    info.openTypeOS2TypoLineGap = 0
    info.openTypeOS2VendorID = "NONE"
    info.openTypeOS2WeightClass = 400
    info.openTypeOS2WidthClass = 7
    info.openTypeOS2WinAscent = 1000
    info.openTypeOS2WinDescent = 300
    info.openTypeGaspRangeRecords = [
        {"rangeMaxPPEM": 65535, "rangeGaspBehavior": [0, 1, 2, 3]}
    ]
    info.postscriptBlueValues = [0, 0, 700, 700]
    info.postscriptFontName = PS_NAME
    info.postscriptFullName = f"{FAMILY} {STYLE}"
    info.postscriptIsFixedPitch = False
    info.postscriptUnderlinePosition = -110
    info.postscriptUnderlineThickness = 62
    info.postscriptWeightName = STYLE


def build(output_path: Path):
    font = Font()
    configure_info(font)
    whites = {}

    def spaced(name, unicodes, draw, width, **options):
        left, right = profile(draw, width)
        sides = (SHORT_STEM_LEFT.get(name) or bearing(left), bearing(right))
        whites[name] = (
            [None if value is None else value + sides[0] for value in left],
            [None if value is None else value + sides[1] for value in right],
        )
        return add_outline(font, name, unicodes, draw, width, side=sides, **options)

    add_outline(font, ".notdef", [], draw_notdef, 720, side=30)
    for name, unicodes, width in (
        ("space", [0x0020], 420),
        ("nbspace", [0x00A0], 420),
    ):
        glyph = font.newGlyph(name)
        glyph.width = width
        glyph.unicodes = unicodes

    for char, draw in LETTER_DRAWERS.items():
        extra = []
        if char == "I":
            extra.append(0x0131)
        if char == "J":
            extra.append(0x0237)
        spaced(char, [ord(char), ord(char.lower()), *extra], draw, LETTER_WIDTHS[char], anchors=True)

    spaced("A.label", [], lambda p: draw_a(p, 860), 860, anchors=True)

    for value, name in enumerate(DIGIT_DRAWERS):
        add_outline(font, name, [ord(str(value))], DIGIT_DRAWERS[name], DIGIT_WIDTHS[name])

    for cp, (name, width, draw) in symbol_drawers().items():
        glyph = add_outline(font, name, [cp], draw, width)
        if name in MARK_KERN:
            left, right = profile(draw, width)
            whites[name] = (
                [None if value is None else value + SIDE for value in left],
                [None if value is None else value + SIDE for value in right],
            )

    add_outline(font, "uni25CC", [0x25CC], draw_dotted_circle, 600, anchors=True)

    SPACING_TO_COMBINING.update({0x005E: 0x0302, 0x007E: 0x0303})
    for cp, mark_cp in sorted(SPACING_TO_COMBINING.items()):
        name = glyph_name(cp)
        glyph = font.newGlyph(name)
        glyph.width = 420
        glyph.unicodes = [cp]
        draw_mark(TransformPen(glyph.getPen(), (1, 0, 0, 1, 210, -40)), mark_cp)

    for cp, name in COMBINING_MARK_NAMES.items():
        glyph = font.newGlyph(name)
        glyph.width = 0
        glyph.unicodes = [cp]
        draw_mark(glyph.getPen(), cp)
        if cp < 0x0320:
            add_anchor(glyph, "_top", 0, CAP)
            add_anchor(glyph, "top", 0, 960)
        else:
            add_anchor(glyph, "_bottom", 0, 0)
            add_anchor(glyph, "bottom", 0, -220)

    caron_alt = font.newGlyph("caron.alt")
    caron_alt.width = 0
    stroke_line(caron_alt.getPen(), 55, 885, -25, 715, 54)
    add_anchor(caron_alt, "_top", 0, CAP)

    specials = [
        ("AE", [0x00C6, 0x00E6], draw_ae, 1120),
        ("Eth", [0x00D0, 0x00F0, 0x0110, 0x0111], draw_eth, 820),
        ("Oslash", [0x00D8, 0x00F8], draw_oslash, 930),
        ("Thorn", [0x00DE, 0x00FE], draw_p, 820),
        ("germandbls", [0x00DF, 0x1E9E], draw_b, 760),
        ("Hbar", [0x0126, 0x0127], draw_hbar, 790),
        ("Lslash", [0x0141, 0x0142], draw_lslash, 640),
        ("OE", [0x0152, 0x0153], draw_oe, 1120),
    ]
    handled = set()
    for name, unicodes, draw, width in specials:
        spaced(name, unicodes, draw, width, anchors=True)
        handled.update(unicodes)

    add_components(
        font,
        "ordfeminine",
        [0x00AA],
        720,
        [("A", (0.6, 0, 0, 0.6, 30, 260))],
        top_y=CAP,
    )
    add_components(
        font,
        "ordmasculine",
        [0x00BA],
        720,
        [("O", (0.6, 0, 0, 0.6, 15, 260))],
        top_y=CAP,
    )
    handled.update({0x00AA, 0x00BA, 0x0131, 0x0237})

    composite_groups = {}
    for cp in sorted(CORE_CODEPOINTS):
        if cp in handled or any(cp in glyph.unicodes for glyph in font):
            continue
        decomposed = unicodedata.normalize("NFD", chr(cp))
        if len(decomposed) < 2:
            continue
        base = decomposed[0].upper()
        marks = tuple(ord(char) for char in decomposed[1:])
        if base in LETTER_DRAWERS and all(mark in COMBINING_MARK_NAMES for mark in marks):
            composite_groups.setdefault((base, marks), []).append(cp)

    for (base, marks), unicodes in composite_groups.items():
        preferred = next((cp for cp in unicodes if chr(cp).isupper()), unicodes[0])
        name = glyph_name(preferred)
        width = font[base].width
        centre = next(anchor.x for anchor in font[base].anchors if anchor.name == "top")
        components = [(base, (1, 0, 0, 1, 0, 0))]
        top_count = 0
        bottom_count = 0
        for mark in marks:
            if mark < 0x0320:
                y_offset = top_count * 190
                top_count += 1
            else:
                y_offset = -bottom_count * 170
                bottom_count += 1
            mark_name = COMBINING_MARK_NAMES[mark]
            if mark == 0x030C and base in {"D", "L", "T"}:
                mark_name = "caron.alt"
            components.append((mark_name, (1, 0, 0, 1, centre, y_offset)))
        add_components(
            font,
            name,
            unicodes,
            width,
            components,
            top_y=CAP + top_count * 190,
            centre=centre,
        )
        handled.update(unicodes)

    missing = CORE_CODEPOINTS - {cp for glyph in font for cp in glyph.unicodes}
    if missing:
        formatted = ", ".join(f"U+{cp:04X}" for cp in sorted(missing))
        raise RuntimeError(f"GF Latin Core coverage is incomplete: {formatted}")

    font.features.text = """
languagesystem DFLT dflt;
languagesystem latn dflt;

feature ss01 {
  featureNames {
    name "Narrow A";
  };
  sub A by A.label;
} ss01;
""".strip() + "\n"

    # Kerning groups: a glyph with marks kerns as its letter does, and the joined
    # letters as the letter on each of their sides.
    right_like = {letter: [letter] for letter in LETTER_DRAWERS}
    left_like = {letter: [letter] for letter in LETTER_DRAWERS}
    for glyph in font:
        if glyph.components and glyph.components[0].baseGlyph in LETTER_DRAWERS and len(glyph.components) > 1:
            right_like[glyph.components[0].baseGlyph].append(glyph.name)
            left_like[glyph.components[0].baseGlyph].append(glyph.name)
    for name, (left, right) in {
        "A.label": ("A", "A"), "AE": ("A", "E"), "OE": ("O", "E"), "Eth": (None, "D"),
        "Oslash": ("O", "O"), "Thorn": ("P", "P"), "germandbls": ("B", "B"),
        "Hbar": ("H", "H"), "Lslash": ("L", "L"),
    }.items():
        if left:
            left_like[left].append(name)
        if right:
            right_like[right].append(name)
    for letter in LETTER_DRAWERS:
        font.groups[f"public.kern1.{letter}"] = right_like[letter]
        font.groups[f"public.kern2.{letter}"] = left_like[letter]

    for first in LETTER_DRAWERS:
        for second in LETTER_DRAWERS:
            if first in STEM_RIGHT or second in STEM_LEFT:
                continue
            if first not in OPEN_RIGHT and second not in OPEN_LEFT:
                continue
            value = kern_between(whites[first][1], whites[second][0])
            if value:
                font.kerning[(f"public.kern1.{first}", f"public.kern2.{second}")] = value
        for mark in MARK_KERN:
            if first in OPEN_RIGHT:
                value = kern_between(whites[first][1], whites[mark][0], MARK_LIMITS)
                if value:
                    font.kerning[(f"public.kern1.{first}", mark)] = value
            if first in OPEN_LEFT:
                value = kern_between(whites[mark][1], whites[first][0], MARK_LIMITS)
                if value:
                    font.kerning[(mark, f"public.kern2.{first}")] = value

    font.glyphOrder = [glyph.name for glyph in font]
    output_path.parent.mkdir(parents=True, exist_ok=True)
    font.save(output_path, overwrite=True, validate=True)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: build_font.py OUTPUT.ufo")
    build(Path(sys.argv[1]).resolve())
