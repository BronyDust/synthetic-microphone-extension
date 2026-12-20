"""Builds icons/*.png: white rounded rectangle with the microphone glyph centered.

The SVG is rasterized here (it only uses lines and arcs) so no browser is needed.
Usage: python tools/build-icons.py
"""
import math
import re
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
SVG = ROOT / "icons" / "microphone--off--filled.svg"

SIZES = (16, 32, 48, 128)
ICON_RATIO = 0.58  # glyph width relative to the icon
CORNER_RATIO = 0.22
SUPERSAMPLE = 8

ARITY = {"M": 2, "L": 2, "H": 1, "V": 1, "C": 6, "A": 7, "Z": 0}


def arc_points(start, radius, rotation, large_arc, sweep, end, steps=48):
    """Endpoints of an SVG elliptical arc -> points on the arc."""
    (x1, y1), (rx, ry), (x2, y2) = start, radius, end
    phi = math.radians(rotation)
    dx, dy = (x1 - x2) / 2, (y1 - y2) / 2
    x1p = math.cos(phi) * dx + math.sin(phi) * dy
    y1p = -math.sin(phi) * dx + math.cos(phi) * dy
    scale = math.hypot(x1p / rx, y1p / ry) or 1
    rx, ry = rx / scale, ry / scale  # out-of-range radii are scaled up per SVG spec
    num = rx**2 * ry**2 - rx**2 * y1p**2 - ry**2 * x1p**2
    coef = math.sqrt(max(num, 0) / (rx**2 * y1p**2 + ry**2 * x1p**2)) or 0
    if large_arc == sweep:
        coef = -coef
    cxp, cyp = coef * rx * y1p / ry, -coef * ry * x1p / rx
    cx = math.cos(phi) * cxp - math.sin(phi) * cyp + (x1 + x2) / 2
    cy = math.sin(phi) * cxp + math.cos(phi) * cyp + (y1 + y2) / 2

    def angle(ux, uy, vx, vy):
        dot = (ux * vx + uy * vy) / (math.hypot(ux, uy) * math.hypot(vx, vy))
        result = math.acos(max(-1, min(1, dot)))
        return -result if ux * vy - uy * vx < 0 else result

    theta = angle(1, 0, (x1p - cxp) / rx, (y1p - cyp) / ry)
    delta = angle((x1p - cxp) / rx, (y1p - cyp) / ry, (-x1p - cxp) / rx, (-y1p - cyp) / ry)
    if not sweep and delta > 0:
        delta -= 2 * math.pi
    elif sweep and delta < 0:
        delta += 2 * math.pi

    points = []
    for i in range(steps + 1):
        t = theta + delta * i / steps
        points.append(
            (
                cx + rx * math.cos(phi) * math.cos(t) - ry * math.sin(phi) * math.sin(t),
                cy + rx * math.sin(phi) * math.cos(t) + ry * math.cos(phi) * math.sin(t),
            )
        )
    return points


def bezier_points(start, c1, c2, end, steps=24):
    points = []
    for i in range(1, steps + 1):
        t, u = i / steps, 1 - i / steps
        points.append(
            (
                u**3 * start[0] + 3 * u * u * t * c1[0] + 3 * u * t * t * c2[0] + t**3 * end[0],
                u**3 * start[1] + 3 * u * u * t * c1[1] + 3 * u * t * t * c2[1] + t**3 * end[1],
            )
        )
    return points


def flatten(d, scale):
    """SVG path data -> list of polygons in pixel coordinates."""
    tokens = re.findall(r"[a-zA-Z]|-?\d*\.?\d+", d)
    polygons, points, start = [], [], None
    x = y = 0
    i = 0
    command = None
    while i < len(tokens):
        if tokens[i].isalpha():
            command = tokens[i]
            i += 1
            if command.upper() == "Z":
                if points:
                    polygons.append(points)
                points, (x, y) = [], start
                command = None
                continue
        elif command is None:
            raise ValueError(f"expected a command at token {i}")

        relative = command.islower()
        op = command.upper()
        args = [float(t) for t in tokens[i : i + ARITY[op]]]
        i += ARITY[op]
        ox, oy = x, y

        def absolute(px, py):
            return (ox + px, oy + py) if relative else (px, py)

        if op == "M":
            if points:
                polygons.append(points)
            x, y = absolute(*args)
            start, points = (x, y), [(x, y)]
        elif op == "L":
            x, y = absolute(*args)
            points.append((x, y))
        elif op == "H":
            x = ox + args[0] if relative else args[0]
            points.append((x, y))
        elif op == "V":
            y = oy + args[0] if relative else args[0]
            points.append((x, y))
        elif op == "C":
            c1, c2 = absolute(args[0], args[1]), absolute(args[2], args[3])
            x, y = absolute(args[4], args[5])
            points.extend(bezier_points((ox, oy), c1, c2, (x, y)))
        elif op == "A":
            end = absolute(args[5], args[6])
            points.extend(arc_points((x, y), args[0:2], args[2], args[3], args[4], end))
            x, y = end
    if points:
        polygons.append(points)
    return [[(px * scale, py * scale) for px, py in poly] for poly in polygons]


def render_glyph(size):
    """Rasterize the 32x32 viewBox SVG into a `size` x `size` L-mode mask."""
    svg = SVG.read_text(encoding="utf-8")
    mask = Image.new("L", (size, size), 0)
    draw = ImageDraw.Draw(mask)
    for d in re.findall(r'<path d="([^"]+)"', svg):
        for polygon in flatten(d, size / 32):
            draw.polygon(polygon, fill=255)
    return mask


def build(size, glyph):
    canvas = Image.new("RGBA", (size * SUPERSAMPLE, size * SUPERSAMPLE), (0, 0, 0, 0))
    ImageDraw.Draw(canvas).rounded_rectangle(
        (0, 0, canvas.width - 1, canvas.height - 1),radius=round(size * SUPERSAMPLE * CORNER_RATIO), fill=(255, 255, 255, 255)
    )

    target = round(size * SUPERSAMPLE * ICON_RATIO)
    ratio = target / glyph.width
    glyph = glyph.resize((target, round(glyph.height * ratio)), Image.Resampling.LANCZOS)
    canvas.paste(
        (0, 0, 0, 255),
        ((canvas.width - glyph.width) // 2, (canvas.height - glyph.height) // 2),
        glyph,
    )
    canvas.resize((size, size), Image.Resampling.LANCZOS).save(ROOT / "icons" / f"icon{size}.png")


def main():
    bbox = render_glyph(1024).getbbox()
    glyph = render_glyph(1024).crop(bbox)  # trim to the drawn area so it centers exactly
    for size in SIZES:
        build(size, glyph)
    print("ok:", ", ".join(f"icon{s}.png" for s in SIZES))


if __name__ == "__main__":
    main()
