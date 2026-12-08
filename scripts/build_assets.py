"""Generates the SVG artwork of the profile README, in dark and light variants.

Usage: python scripts/build_assets.py [path-to-font.ttf]

Lettering is converted to outlines from Bahnschrift, which ships with Windows,
so the artwork renders the same on every device. Each project seal takes the
geometry of its ring from the SHA-256 digest of the project name.
"""

from __future__ import annotations

import hashlib
import math
import struct
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets"
DEFAULT_FONT = Path("C:/Windows/Fonts/bahnschrift.ttf")
TAU = math.tau
DRAW = (
    "@keyframes draw{from{stroke-dasharray:1.05;stroke-dashoffset:1.05}"
    "to{stroke-dasharray:1.05;stroke-dashoffset:0}}"
)

THEMES = {
    "dark": {
        "fg": "#E6EDF3",
        "muted": "#9198A1",
        "lime": "#B1EE38",
        "teal": "#3DE0B0",
        "azure": "#45B1FF",
        "rose": "#FF62A6",
        "field": 0.46,
        "under": 0.2,
        "beam": 0.5,
    },
    "light": {
        "fg": "#1F2328",
        "muted": "#59636E",
        "lime": "#4F9A00",
        "teal": "#0A8F78",
        "azure": "#1769D6",
        "rose": "#C92C7A",
        "field": 0.5,
        "under": 0.14,
        "beam": 0.3,
    },
}

PROJECTS = [
    ("CodigoActivo", "code", ("lime", "azure")),
    ("BackupZCrypt", "lock", ("azure", "rose")),
    ("Passium", "key", ("rose", "lime")),
]

SEAL_GLYPHS = {
    "code": ["M40.5 38.5 31 48l9.5 9.5", "M55.5 38.5 65 48l-9.5 9.5", "M51.5 34.5l-7 27"],
    "lock": [
        "M36 46.5h24a3 3 0 0 1 3 3v12a3 3 0 0 1-3 3H36a3 3 0 0 1-3-3v-12a3 3 0 0 1 3-3z",
        "M39.5 46.5V40a8.5 8.5 0 0 1 17 0v6.5",
        "M48 53.5v4",
    ],
    "key": [
        "M47.5 55.5a7.5 7.5 0 1 1-15 0 7.5 7.5 0 0 1 15 0z",
        "M45.3 50.2 63.5 32",
        "M56.5 39l4.5 4.5",
        "M60.5 35l3.5 3.5",
    ],
    "node": ["M54 48a6 6 0 1 1-12 0 6 6 0 0 1 12 0z", "M48 30v12", "M48 54v12"],
}

ICONS = {
    "privacy": {
        "color": "azure",
        "base": [
            "M4.5 24C9.5 14.8 16.2 11 24 11s14.5 3.8 19.5 13C38.5 33.2 31.8 37 24 37S9.5 33.2 4.5 24z",
            "M29.5 24a5.5 5.5 0 1 1-11 0 5.5 5.5 0 0 1 11 0z",
        ],
        "accent": ["M8.5 39.5l31-31"],
        "accent_color": "rose",
    },
    "security": {
        "color": "lime",
        "base": ["M24 5.5 39.5 11v12c0 9.8-6.3 16.4-15.5 19.5C14.8 39.4 8.5 32.8 8.5 23V11z"],
        "accent": ["M16.8 24.2l5 5 9.4-10.4"],
        "accent_color": "teal",
    },
    "free": {
        "color": "rose",
        "base": ["M42.5 24a18.5 18.5 0 1 1-37 0 18.5 18.5 0 0 1 37 0z"],
        "accent": ["M17.6 17.6a9 9 0 1 1 0 12.8"],
        "accent_color": "lime",
    },
    "tested": {
        "color": "teal",
        "base": [
            "M18.5 6.5h11",
            "M20.5 6.5v11L9.7 36.6a3.3 3.3 0 0 0 2.9 4.9h22.8a3.3 3.3 0 0 0 2.9-4.9L27.5 17.5v-11",
        ],
        "accent": ["M14.5 31.5h19"],
        "accent_color": "azure",
    },
}

STACK = [
    ("Vue 3", "TypeScript SPA", "lime"),
    ("nginx", "reverse proxy", "teal"),
    ("ASP.NET Core", "REST API, EF Core", "azure"),
    ("PostgreSQL", "database", "rose"),
]


def n(value: float, digits: int = 1) -> str:
    text = f"{value:.{digits}f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text


@dataclass
class Glyph:
    char: str
    path: str
    left: float
    right: float


@dataclass
class Run:
    glyphs: list
    x: float
    width: float

    @property
    def path(self) -> str:
        return "".join(glyph.path for glyph in self.glyphs)


class Font:
    """Minimal TrueType reader: character map, metrics and glyph outlines."""

    def __init__(self, path: Path):
        self.data = Path(path).read_bytes()
        self.tables = {}
        for index in range(self._u16(4)):
            tag, _, offset, _ = struct.unpack_from(">4sIII", self.data, 12 + 16 * index)
            self.tables[tag.decode("latin-1")] = offset
        head = self.tables["head"]
        self.upm = self._u16(head + 18)
        self.long_loca = self._i16(head + 50) == 1
        self.metric_count = self._u16(self.tables["hhea"] + 34)
        self.cmap = self._read_cmap()
        self.cap_height = self.bounds(self.cmap[ord("H")])[3]

    def _u16(self, offset: int) -> int:
        return struct.unpack_from(">H", self.data, offset)[0]

    def _i16(self, offset: int) -> int:
        return struct.unpack_from(">h", self.data, offset)[0]

    def _read_cmap(self) -> dict:
        base = self.tables["cmap"]
        table = None
        for index in range(self._u16(base + 2)):
            platform, encoding, offset = struct.unpack_from(">HHI", self.data, base + 4 + 8 * index)
            if self._u16(base + offset) == 4 and (platform, encoding) in ((3, 1), (0, 3), (0, 4)):
                table = base + offset
        if table is None:
            raise ValueError("The font has no Unicode BMP character map")
        doubled = self._u16(table + 6)
        ends = table + 14
        starts = ends + doubled + 2
        deltas = starts + doubled
        ranges = deltas + doubled
        mapping = {}
        for segment in range(doubled // 2):
            end = self._u16(ends + 2 * segment)
            start = self._u16(starts + 2 * segment)
            delta = self._i16(deltas + 2 * segment)
            range_offset = self._u16(ranges + 2 * segment)
            for code in range(start, min(end, 0xFFFE) + 1):
                if range_offset == 0:
                    glyph = (code + delta) & 0xFFFF
                else:
                    glyph = self._u16(ranges + 2 * segment + range_offset + 2 * (code - start))
                    if glyph:
                        glyph = (glyph + delta) & 0xFFFF
                if glyph:
                    mapping[code] = glyph
        return mapping

    def _glyph_offset(self, glyph: int):
        loca = self.tables["loca"]
        if self.long_loca:
            start, end = struct.unpack_from(">II", self.data, loca + 4 * glyph)
        else:
            start, end = (2 * value for value in struct.unpack_from(">HH", self.data, loca + 2 * glyph))
        return self.tables["glyf"] + start if end > start else None

    def bounds(self, glyph: int) -> tuple:
        offset = self._glyph_offset(glyph)
        if offset is None:
            return (0, 0, 0, 0)
        return struct.unpack_from(">4h", self.data, offset + 2)

    def advance(self, glyph: int) -> int:
        return self._u16(self.tables["hmtx"] + 4 * min(glyph, self.metric_count - 1))

    def contours(self, glyph: int) -> list:
        offset = self._glyph_offset(glyph)
        if offset is None:
            return []
        count = self._i16(offset)
        if count < 0:
            return self._composite(offset + 10)
        data = self.data
        cursor = offset + 10
        ends = struct.unpack_from(f">{count}H", data, cursor)
        cursor += 2 * count
        cursor += 2 + self._u16(cursor)
        total = ends[-1] + 1
        flags = []
        while len(flags) < total:
            flag = data[cursor]
            cursor += 1
            flags.append(flag)
            if flag & 8:
                flags.extend([flag] * data[cursor])
                cursor += 1
        axes = []
        for short_bit, same_bit in ((2, 16), (4, 32)):
            values = []
            value = 0
            for flag in flags:
                if flag & short_bit:
                    value += data[cursor] if flag & same_bit else -data[cursor]
                    cursor += 1
                elif not flag & same_bit:
                    value += self._i16(cursor)
                    cursor += 2
                values.append(value)
            axes.append(values)
        points = [(x, y, flag & 1) for x, y, flag in zip(axes[0], axes[1], flags)]
        result = []
        first = 0
        for end in ends:
            result.append(points[first : end + 1])
            first = end + 1
        return result

    def _composite(self, cursor: int) -> list:
        result = []
        while True:
            flags, glyph = struct.unpack_from(">HH", self.data, cursor)
            cursor += 4
            if flags & 1:
                dx, dy = struct.unpack_from(">hh", self.data, cursor)
                cursor += 4
            else:
                dx, dy = struct.unpack_from(">bb", self.data, cursor)
                cursor += 2
            scale_x = scale_y = 1.0
            if flags & 0x08:
                scale_x = scale_y = self._i16(cursor) / 16384
                cursor += 2
            elif flags & 0x40:
                scale_x = self._i16(cursor) / 16384
                scale_y = self._i16(cursor + 2) / 16384
                cursor += 4
            elif flags & 0x80:
                scale_x = self._i16(cursor) / 16384
                scale_y = self._i16(cursor + 6) / 16384
                cursor += 8
            for contour in self.contours(glyph):
                result.append([(x * scale_x + dx, y * scale_y + dy, on) for x, y, on in contour])
            if not flags & 0x20:
                return result

    def outline(self, glyph: int, scale: float, origin_x: float, origin_y: float) -> str:
        def point(pair) -> str:
            return f"{n(origin_x + pair[0] * scale)} {n(origin_y - pair[1] * scale)}"

        path = ""
        for contour in self.contours(glyph):
            start = next((index for index, item in enumerate(contour) if item[2]), None)
            if start is None:
                origin = ((contour[-1][0] + contour[0][0]) / 2, (contour[-1][1] + contour[0][1]) / 2)
                sequence = list(contour)
            else:
                origin = contour[start][:2]
                sequence = contour[start + 1 :] + contour[:start]
            path += "M" + point(origin)
            pending = None
            for x, y, on in sequence + [(origin[0], origin[1], 1)]:
                if on:
                    path += f"Q{point(pending)} {point((x, y))}" if pending else f"L{point((x, y))}"
                    pending = None
                    continue
                if pending:
                    middle = ((pending[0] + x) / 2, (pending[1] + y) / 2)
                    path += f"Q{point(pending)} {point(middle)}"
                pending = (x, y)
            path += "Z"
        return path

    def layout(self, text, size, x, y, tracking=0.0, anchor="start", kerning=None) -> Run:
        scale = size / self.upm
        glyphs = [self.cmap.get(ord(char), 0) for char in text]
        advances = []
        for index, glyph in enumerate(glyphs):
            pair = text[index : index + 2]
            advances.append(self.advance(glyph) * scale + tracking + (kerning or {}).get(pair, 0) * size)
        width = sum(advances) - tracking
        if anchor == "middle":
            x -= width / 2
        elif anchor == "end":
            x -= width
        run = Run([], x, width)
        pen = x
        for char, glyph, advance in zip(text, glyphs, advances):
            path = self.outline(glyph, scale, pen, y)
            if path:
                left, _, right, _ = self.bounds(glyph)
                run.glyphs.append(Glyph(char, path, pen + left * scale, pen + right * scale))
            pen += advance
        return run


def open_spline(points: list) -> str:
    middles = [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, b in zip(points, points[1:])]
    path = f"M{n(middles[0][0], 2)} {n(middles[0][1], 2)}"
    path += f"Q{n(points[1][0], 2)} {n(points[1][1], 2)} {n(middles[1][0], 2)} {n(middles[1][1], 2)}"
    for previous, middle in zip(middles[1:], middles[2:]):
        path += f"t{n(middle[0] - previous[0], 2)} {n(middle[1] - previous[1], 2)}"
    return path


def closed_spline(points: list) -> str:
    count = len(points)
    middles = [
        ((points[i][0] + points[(i + 1) % count][0]) / 2, (points[i][1] + points[(i + 1) % count][1]) / 2)
        for i in range(count)
    ]
    path = f"M{n(middles[0][0], 2)} {n(middles[0][1], 2)}"
    path += f"Q{n(points[1][0], 2)} {n(points[1][1], 2)} {n(middles[1][0], 2)} {n(middles[1][1], 2)}"
    for index in range(2, count + 1):
        middle = middles[index % count]
        path += f"T{n(middle[0], 2)} {n(middle[1], 2)}"
    return path + "Z"


def document(width, height, label, style, body) -> str:
    naming = f'role="img" aria-label="{label}"><title>{label}</title>' if label else 'aria-hidden="true">'
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" '
        f'height="{height}" fill="none" {naming}'
        f"<style>{style}@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>"
        f"{body}</svg>"
    )


def gradient(name, stops, x1, y1, x2, y2, units="userSpaceOnUse") -> str:
    inner = "".join(
        f'<stop offset="{n(offset, 3)}" stop-color="{color}"'
        + (f' stop-opacity="{n(opacity, 2)}"' if opacity < 1 else "")
        + "/>"
        for offset, color, opacity in stops
    )
    return (
        f'<linearGradient id="{name}" gradientUnits="{units}" x1="{n(x1)}" y1="{n(y1)}" '
        f'x2="{n(x2)}" y2="{n(y2)}">{inner}</linearGradient>'
    )


def hero(font: Font, theme: dict) -> str:
    width, height = 1200, 336
    word = "HIDDEN SPACE"
    kerning = {"PA": -0.055, "AC": -0.02, "DE": -0.005}
    span = 1100
    probe = font.layout(word, 100, 0, 0, 7, kerning=kerning)
    size = 100 * span / probe.width
    baseline = 206
    run = font.layout(word, size, (width - span) / 2, baseline, 0.07 * size, kerning=kerning)
    cap_top = baseline - font.cap_height * size / font.upm
    weight = size * 0.05
    step = 15
    spacing = 7
    rows = [26 + spacing * index for index in range(35)]
    centre = (rows[0] + rows[-1]) / 2
    reach = (rows[-1] - rows[0]) / 2

    def wave(row: int, x: float) -> float:
        return (
            rows[row]
            + 7.5 * math.sin(x / 92 + row * 0.2)
            + 3.2 * math.sin(x / 39 - row * 0.29 + 1.1)
        )

    def line(row: int, first: int, last: int) -> str:
        return open_spline([(step * k, wave(row, step * k)) for k in range(first, last + 1)])

    field = []
    for row, y in enumerate(rows):
        strength = max(0.0, 1 - (abs(y - centre) / reach) ** 2.4)
        if strength < 0.04:
            continue
        field.append(
            f'<path pathLength="1" stroke-opacity="{n(strength * theme["field"], 2)}" '
            f'style="animation-delay:{n(0.02 * row, 2)}s" d="{line(row, -1, width // step + 1)}"/>'
        )

    sweep = 1.9
    travel = width + 320

    def arrival(x: float) -> float:
        return sweep * (x + 160) / travel

    letters = []
    unders = []
    mask = []
    for glyph in run.glyphs:
        first = math.floor((glyph.left - weight) / step) - 1
        last = math.ceil((glyph.right + weight) / step) + 1
        moment = arrival((glyph.left + glyph.right) / 2)
        strokes = "".join(
            f'<path d="{line(row, first, last)}"/>'
            for row, y in enumerate(rows)
            if cap_top - 16 <= y <= baseline + 16
        )
        letters.append(f'<g class="l" style="animation-delay:{n(0.85 + moment, 2)}s">{strokes}</g>')
        unders.append(
            f'<path class="u" style="animation-delay:{n(0.85 + moment, 2)}s,{n(8.6 + moment, 2)}s" '
            f'd="{glyph.path}"/>'
        )
        mask.append(glyph.path)

    tagline = font.layout("Software you can host, read and trust.", 43, run.glyphs[0].left, 296, 0.4)
    left, right = run.glyphs[0].left, run.glyphs[-1].right
    style = (
        ".f path{animation:draw 1.5s cubic-bezier(.45,0,.2,1) backwards}"
        ".l{animation:lit .75s ease-out backwards}"
        f".u{{opacity:{theme['under']};animation:rise .75s ease-out backwards,glow 16s linear 3}}"
        f".b{{opacity:0;animation:sweep {sweep}s linear .9s backwards,pass 16s linear 8.9s 3}}"
        ".t{animation:rise .9s ease-out 2.9s backwards}"
        f"{DRAW}"
        "@keyframes lit{from{opacity:0;stroke-width:.7px}}"
        "@keyframes rise{from{opacity:0}}"
        f"@keyframes glow{{2%{{opacity:.62}}9%,100%{{opacity:{theme['under']}}}}}"
        f"@keyframes sweep{{0%{{transform:translateX(-160px);opacity:0}}8%,92%{{opacity:1}}"
        f"100%{{transform:translateX({width + 160}px);opacity:0}}}}"
        f"@keyframes pass{{0%{{transform:translateX(-160px);opacity:0}}1%,10.8%{{opacity:.75}}"
        f"11.875%,100%{{transform:translateX({width + 160}px);opacity:0}}}}"
    )
    defs = (
        "<defs>"
        + gradient(
            "gf",
            [
                (0, theme["lime"], 0),
                (0.1, theme["lime"], 1),
                (0.5, theme["teal"], 1),
                (0.9, theme["azure"], 1),
                (1, theme["azure"], 0),
            ],
            0,
            0,
            width,
            0,
        )
        + gradient(
            "gt",
            [(0, theme["lime"], 1), (0.48, theme["teal"], 1), (1, theme["azure"], 1)],
            left,
            cap_top,
            right,
            baseline,
        )
        + f'<radialGradient id="gb"><stop offset="0" stop-color="{theme["rose"]}" '
        f'stop-opacity="{theme["beam"]}"/><stop offset="1" stop-color="{theme["rose"]}" '
        'stop-opacity="0"/></radialGradient>'
        + f'<mask id="w" maskUnits="userSpaceOnUse" x="0" y="0" width="{width}" height="{height}">'
        f'<path fill="#fff" stroke="#fff" stroke-width="{n(weight)}" d="{"".join(mask)}"/></mask>'
        "</defs>"
    )
    body = (
        defs
        + f'<g class="f" stroke="url(#gf)" stroke-width="1">{"".join(field)}</g>'
        + f'<g fill="url(#gt)" stroke="url(#gt)" stroke-width="{n(weight)}">{"".join(unders)}</g>'
        + f'<g mask="url(#w)" stroke="url(#gt)" stroke-width="4.1">{"".join(letters)}</g>'
        + f'<rect class="b" x="-90" y="{rows[0] - 22}" width="180" height="{rows[-1] - rows[0] + 30}" fill="url(#gb)"/>'
        + f'<path class="t" fill="{theme["fg"]}" d="{tagline.path}"/>'
    )
    return document(width, height, "Hidden Space. Software you can host, read and trust.", style, body)


def seal(name: str, glyph: str, pair: tuple, theme: dict) -> str:
    digest = hashlib.sha256(name.encode("utf-8")).digest()
    lobes = 9 + digest[0] % 10
    strands = 2 + digest[1] % 3
    swing = 3.2 + (digest[2] % 6) * 0.3
    overtone = 0.12 + (digest[3] % 5) * 0.07
    phase = digest[4] / 255 * TAU
    radius = 38.4
    samples = lobes * 12
    ring = []
    for strand in range(strands):
        offset = TAU * strand / strands + phase
        points = []
        for index in range(samples):
            angle = TAU * index / samples
            reach = radius + swing * (
                math.sin(lobes * angle + offset) + overtone * math.sin(2 * lobes * angle - offset)
            )
            points.append((48 + reach * math.cos(angle), 48 + reach * math.sin(angle)))
        ring.append(f'<path pathLength="1" d="{closed_spline(points)}"/>')
    inner = radius - swing * (1 + overtone) - 3.4
    style = (
        ".r{transform-origin:48px 48px;animation:spin 70s linear infinite}"
        ".r path{animation:draw 2.2s ease-out backwards}"
        ".g path{animation:draw 1.2s ease-out .5s backwards}"
        "@keyframes spin{to{transform:rotate(360deg)}}"
        f"{DRAW}"
    )
    marks = "".join(f'<path pathLength="1" d="{path}"/>' for path in SEAL_GLYPHS[glyph])
    body = (
        "<defs>"
        + gradient("gs", [(0, theme[pair[0]], 1), (1, theme[pair[1]], 1)], 10, 10, 86, 86)
        + "</defs>"
        + f'<g class="r" stroke="url(#gs)" stroke-width="1.15">{"".join(ring)}'
        f'<circle cx="48" cy="48" r="{n(inner)}" stroke-width=".7" opacity=".55"/></g>'
        + f'<g class="g" stroke="{theme["fg"]}" stroke-width="3" stroke-linecap="round" '
        f'stroke-linejoin="round">{marks}</g>'
    )
    return document(96, 96, f"{name} seal", style, body)


def icon(name: str, theme: dict) -> str:
    spec = ICONS[name]
    delay = list(ICONS).index(name) * -3
    style = (
        f".a path{{stroke-dasharray:1.05;animation:redraw 12s ease-in-out {n(delay)}s infinite}}"
        "@keyframes redraw{0%{stroke-dashoffset:1.05}9%,92%{stroke-dashoffset:0}100%{stroke-dashoffset:-1.05}}"
    )
    base = "".join(f'<path d="{path}"/>' for path in spec["base"])
    accent = "".join(f'<path pathLength="1" d="{path}"/>' for path in spec["accent"])
    body = (
        f'<g stroke-width="2.7" stroke-linecap="round" stroke-linejoin="round">'
        f'<g stroke="{theme[spec["color"]]}">{base}</g>'
        f'<g class="a" stroke="{theme[spec["accent_color"]]}">{accent}</g></g>'
    )
    return document(48, 48, name, style, body)


def stack(font: Font, theme: dict) -> str:
    width, height = 1200, 236
    centres = [150, 450, 750, 1040]
    level = 124
    ring = 13
    body = "<defs>" + gradient(
        "gp",
        [(0, theme["lime"], 1), (0.33, theme["teal"], 1), (0.67, theme["azure"], 1), (1, theme["rose"], 1)],
        centres[0],
        0,
        centres[-1],
        0,
    ) + "</defs>"
    tag = font.layout("Docker", 25, 352, 29, 0.6)
    frame_left, frame_right, frame_top, frame_bottom, corner = 322, 1178, 20, 216, 14
    body += (
        f'<path stroke="{theme["muted"]}" stroke-width="1.4" stroke-dasharray="2 7" stroke-linecap="round" '
        f'opacity=".75" d="M{n(tag.x + tag.width + 12)} {frame_top}H{frame_right - corner}'
        f"a{corner} {corner} 0 0 1 {corner} {corner}V{frame_bottom - corner}"
        f"a{corner} {corner} 0 0 1 -{corner} {corner}H{frame_left + corner}"
        f"a{corner} {corner} 0 0 1 -{corner} -{corner}V{frame_top + corner}"
        f'a{corner} {corner} 0 0 1 {corner} -{corner}H{n(tag.x - 12)}"/>'
        f'<path fill="{theme["muted"]}" d="{tag.path}"/>'
    )
    links = "".join(
        f"M{a + ring + 7} {level}H{b - ring - 7}" for a, b in zip(centres, centres[1:])
    )
    body += f'<path stroke="{theme["muted"]}" stroke-width="2" stroke-linecap="round" opacity=".55" d="{links}"/>'
    beats = ""
    for index, (title, role, color) in enumerate(STACK):
        x = centres[index]
        reached = ((x - centres[0]) / (centres[-1] - centres[0]) + 0.045) / 1.045
        out, back = 40 * reached, 50 + 40 * (1 - reached)
        frames = [(out - 1.5, 1), (out, 1.3), (out + 9, 1), (back - 1.5, 1), (back, 1.3), (back + 9, 1)]
        if frames[2][0] >= frames[3][0]:
            del frames[2:4]
        beats += f"@keyframes b{index}{{0%,100%{{transform:scale(1)}}" + "".join(
            f"{n(max(moment, 0.1))}%{{transform:scale({size})}}" for moment, size in frames
        ) + "}"
        body += (
            f'<circle class="n" style="animation-name:b{index}" cx="{x}" cy="{level}" '
            f'r="{ring}" stroke="{theme[color]}" stroke-width="3.2"/>'
            f'<circle cx="{x}" cy="{level}" r="3.6" fill="{theme[color]}"/>'
            f'<path fill="{theme["fg"]}" d="{font.layout(title, 39, x, 78, 0.3, "middle").path}"/>'
            f'<path fill="{theme["muted"]}" d="{font.layout(role, 25.5, x, 184, 0.3, "middle").path}"/>'
        )
    track = f"M{centres[0]} {level}H{centres[-1]}"
    body += (
        f'<path class="p" pathLength="1" stroke="url(#gp)" stroke-width="3.6" stroke-linecap="round" d="{track}"/>'
    )
    style = (
        ".p{stroke-dasharray:.045 1.2;stroke-dashoffset:.05;animation:run 6.4s linear infinite}"
        ".n{transform-box:fill-box;transform-origin:center;animation:6.4s linear infinite}"
        "@keyframes run{0%,90%,100%{stroke-dashoffset:.045}40%,50%{stroke-dashoffset:-1}}"
        + beats
    )
    label = (
        "Vue 3 and TypeScript single-page app in the browser, served through nginx as reverse proxy "
        "to an ASP.NET Core REST API with EF Core and a PostgreSQL database, all running in Docker"
    )
    return document(width, height, label, style, body)


def band(theme: dict) -> str:
    width, height = 1200, 44
    left, right, level = 70, 1130, 22
    strands = []
    for strand in range(3):
        points = []
        for index in range(-1, 108):
            x = left + (right - left) * index / 106
            inside = min(max((x - left) / (right - left), 0), 1)
            swell = 10.5 * math.sin(math.pi * inside) ** 0.8
            points.append((x, level + swell * math.sin(x / 34 + TAU * strand / 3)))
        strands.append(
            f'<path pathLength="1" style="animation-delay:{n(-2.6 * strand)}s" d="{open_spline(points)}"/>'
        )
    style = (
        ".s path{stroke-dasharray:.19 .01;animation:flow 7.8s linear infinite}"
        "@keyframes flow{to{stroke-dashoffset:-.2}}"
    )
    body = (
        "<defs>"
        + gradient(
            "gw",
            [(0, theme["lime"], 1), (0.5, theme["azure"], 1), (1, theme["rose"], 1)],
            left,
            0,
            right,
            0,
        )
        + "</defs>"
        + f'<g class="s" stroke="url(#gw)" stroke-width="1.5" stroke-linecap="round">{"".join(strands)}</g>'
        + f'<circle cx="{left - 9}" cy="{level}" r="5" stroke="{theme["lime"]}" stroke-width="2.4"/>'
        + f'<circle cx="{right + 9}" cy="{level}" r="5" stroke="{theme["rose"]}" stroke-width="2.4"/>'
    )
    return document(width, height, "", style, body)


def main() -> None:
    font = Font(Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_FONT)
    for mode, theme in THEMES.items():
        folder = OUT / mode
        folder.mkdir(parents=True, exist_ok=True)
        files = {
            "hero": hero(font, theme),
            "stack": stack(font, theme),
            "band": band(theme),
        }
        for name, glyph, pair in PROJECTS:
            files[f"seal-{name.lower()}"] = seal(name, glyph, pair, theme)
        for name in ICONS:
            files[f"icon-{name}"] = icon(name, theme)
        for name, content in files.items():
            target = folder / f"{name}.svg"
            target.write_text(content, encoding="utf-8", newline="\n")
            print(f"{target.relative_to(ROOT)}  {len(content) / 1024:.1f} kB")


if __name__ == "__main__":
    main()
