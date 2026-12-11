"""Generates the SVG artwork of the profile README and the header and footer of
every project README, in dark and light variants.

Usage: python scripts/build_assets.py [path-to-font.ttf]

Lettering is converted to outlines from Bahnschrift, which ships with Windows,
so the artwork renders the same on every device. Every project seal shares the
same ring and takes its colours from the accent of the project's own interface.
"""

from __future__ import annotations

import math
import struct
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets"
DEFAULT_FONT = Path("C:/Windows/Fonts/bahnschrift.ttf")
TAU = math.tau
CLOCK = 12
MAX_SIZE = 190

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
    },
}

PROJECTS = [
    ("CodigoActivo", "code", {"dark": ("#EB8F06", "#FFC36B"), "light": ("#EB8F06", "#9A5200")}),
    ("BackupZCrypt", "lock", {"dark": ("#43A672", "#A3DFBE"), "light": ("#43A672", "#2F7E55")}),
    ("Passium", "key", {"dark": ("#7B5CE0", "#B9A8F2"), "light": ("#7B5CE0", "#512BD4")}),
]

BANNERS = [
    (
        "BackupZCrypt",
        "BackupZCrypt",
        "Encrypted backups only your password can open.",
        {"dark": ("#BDF05E", "#58C75A", "#14B89A"), "light": ("#6A9A0A", "#2E8F42", "#0B7F6A")},
    ),
    (
        "CodigoActivo",
        "Código Activo",
        "Website and platform of a coding nonprofit in León.",
        {"dark": ("#FFC34D", "#F98F20", "#FF5E62"), "light": ("#A86400", "#C9520A", "#C62B45")},
    ),
    (
        "Muxly",
        "Muxly",
        "Drop a video in a folder and get it converted.",
        {"dark": ("#FFB347", "#FF5E7E", "#9B73FF"), "light": ("#C26A00", "#D92B55", "#6D3BE0")},
    ),
    (
        "Passium",
        "Passium",
        "Measure, check and generate passwords.",
        {"dark": ("#7C83FF", "#9B5CF6", "#D08BFF"), "light": ("#312E81", "#6D28D9", "#A63FE0")},
    ),
    (
        "Qrypt",
        "Qrypt",
        "A code-focused theme for degoog.",
        {"dark": ("#4FD6BE", "#7DD3FC", "#C4A5FF"), "light": ("#0A8F78", "#0B76C2", "#7C3AED")},
    ),
]

KERNING = {
    "PA": -0.055,
    "AC": -0.02,
    "DE": -0.005,
    "LY": -0.06,
    "RY": -0.02,
    "YP": -0.03,
    "XL": -0.01,
}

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

    def ascent(self, text: str) -> int:
        return max(self.bounds(self.cmap[ord(char)])[3] for char in text if char != " ")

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


def spline_steps(points: list) -> tuple:
    middles = [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, b in zip(points, points[1:])]
    start = f"{n(middles[0][0], 2)} {n(middles[0][1], 2)}"
    steps = f"Q{n(points[1][0], 2)} {n(points[1][1], 2)} {n(middles[1][0], 2)} {n(middles[1][1], 2)}"
    for previous, middle in zip(middles[1:], middles[2:]):
        steps += f"t{n(middle[0] - previous[0], 2)} {n(middle[1] - previous[1], 2)}"
    return start, steps


def open_spline(points: list) -> str:
    start, steps = spline_steps(points)
    return f"M{start}{steps}"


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


def blend(first: str, second: str, share: float) -> str:
    channels = [
        round(int(first[i : i + 2], 16) * (1 - share) + int(second[i : i + 2], 16) * share) for i in (1, 3, 5)
    ]
    return "#" + "".join(f"{channel:02X}" for channel in channels)


def gradient(name, stops, x1, y1, x2, y2) -> str:
    inner = "".join(
        f'<stop offset="{n(offset, 3)}" stop-color="{color}"'
        + (f' stop-opacity="{n(opacity, 2)}"' if opacity < 1 else "")
        + "/>"
        for offset, color, opacity in stops
    )
    return (
        f'<linearGradient id="{name}" gradientUnits="userSpaceOnUse" x1="{n(x1)}" y1="{n(y1)}" '
        f'x2="{n(x2)}" y2="{n(y2)}">{inner}</linearGradient>'
    )


def flow_field(
    theme: dict, colours: tuple, width: int, rows: list, band: tuple, shape: str, span: tuple, fade: int
) -> tuple:
    """Flowing field of fine lines that turn into bold stripes inside a clip shape.

    The lines travel inside a mask while the gradient they reveal stays put, so
    the colours never move. Returns the style rules, the defs and the body.
    """
    step = 20
    period = 600
    centre = (rows[0] + rows[-1]) / 2
    reach = (rows[-1] - rows[0]) / 2
    top, tall = rows[0] - 12, rows[-1] - rows[0] + 24
    lines = thin = thick = ""
    for row, y in enumerate(rows):
        strength = max(0.0, 1 - (abs(y - centre) / reach) ** 2.4)
        if strength < 0.04:
            continue
        points = []
        for mark in range(-period // step - 1, width // step + 2):
            turn = TAU * step * mark / period
            points.append(
                (step * mark, y + 7.5 * math.sin(turn + row * 0.2) + 3.2 * math.sin(3 * turn - row * 0.29 + 1.1))
            )
        lines += f'<path id="r{row}" d="{open_spline(points)}"/>'
        thin += f'<use href="#r{row}" stroke-opacity="{n(strength * theme["field"], 2)}"/>'
        if band[0] <= y <= band[1]:
            thick += f'<use href="#r{row}"/>'
    left, right = span
    first, second, third = colours
    stops = [
        (0, first, 0),
        (fade / width, first, 1),
        (left / width, first, 1),
        ((left + 0.48 * (right - left)) / width, second, 1),
        (right / width, third, 1),
        (1 - fade / width, third, 1),
        (1, third, 0),
    ]
    defs = (
        f'{lines}<clipPath id="c">{shape}</clipPath>'
        + gradient("g", stops, 0, 0, width, 0)
        + f'<mask id="m" style="mask-type:alpha" maskUnits="userSpaceOnUse" x="0" y="{top}" '
        f'width="{width}" height="{tall}"><g class="f" stroke="#fff">{thin}</g>'
        f'<g clip-path="url(#c)"><rect y="{top}" width="{width}" height="{tall}" fill="#fff" '
        f'fill-opacity="{theme["under"]}"/><g class="f" stroke="#fff" stroke-width="4.1">{thick}</g></g>'
        "</mask>"
    )
    style = (
        f".f{{animation:flow {CLOCK}s steps({30 * CLOCK}) infinite}}"
        f"@keyframes flow{{to{{transform:translateX({period}px)}}}}"
    )
    body = f'<rect y="{top}" width="{width}" height="{tall}" fill="url(#g)" mask="url(#m)"/>'
    return style, defs, body


def hero(font: Font, theme: dict, colours: tuple, name: str, tagline: str, anchor="middle") -> str:
    width, height = 1200, 336
    word = name.upper()
    probe = font.layout(word, 100, 0, 0, 7, kerning=KERNING)
    size = min(100 * 1100 / probe.width, MAX_SIZE)
    middle = 154.7901
    cap = font.cap_height * size / font.upm
    baseline = middle + cap / 2
    run = font.layout(word, size, width / 2, baseline, 0.07 * size, "middle", KERNING)
    cap_top = baseline - font.ascent(word) * size / font.upm
    left, right = run.glyphs[0].left, run.glyphs[-1].right
    grow = size * 0.025
    slant = grow * math.sqrt(0.5)
    shifts = [(0, 0), (grow, 0), (-grow, 0), (0, grow), (0, -grow)]
    shifts += [(a * slant, b * slant) for a in (1, -1) for b in (1, -1)]
    letters = "".join(f'<use href="#w" x="{n(dx, 2)}" y="{n(dy, 2)}"/>' for dx, dy in shifts)
    style, defs, body = flow_field(
        theme,
        colours,
        width,
        [26 + 7 * index for index in range(35)],
        (cap_top - 16, baseline + 16),
        letters,
        (left, right),
        40,
    )
    caption = font.layout(tagline, 43, left if anchor == "start" else width / 2, 296, 0.4, anchor)
    body = (
        f'<defs><path id="w" d="{run.path}"/>{defs}</defs>{body}'
        f'<path fill="{theme["fg"]}" d="{caption.path}"/>'
    )
    return document(width, height, f"{name}. {tagline}", style, body)


def tide(theme: dict, colours: tuple) -> str:
    width, height = 1200, 176
    rows = [18 + 7 * index for index in range(21)]
    level = (rows[0] + rows[-1]) / 2
    left, right, swell = 100, 1100, 50

    def reach(x: float) -> float:
        share = (x - left) / (right - left)
        return swell * math.sin(math.pi * share) ** 0.8 * (0.36 + 0.64 * math.cos(5 * math.pi * (share - 0.5)) ** 2)

    marks = [left + 10 * index for index in range((right - left) // 10 + 1)]
    upper_start, upper = spline_steps(
        [(left - 10, level)] + [(x, level - reach(x)) for x in marks] + [(right + 10, level)]
    )
    lower_start, lower = spline_steps(
        [(right + 10, level)] + [(x, level + reach(x)) for x in reversed(marks)] + [(left - 10, level)]
    )
    shape = f'<path d="M{upper_start}{upper}L{lower_start}{lower}Z"/>'
    style, defs, body = flow_field(
        theme,
        colours,
        width,
        rows,
        (level - swell - 12, level + swell + 12),
        shape,
        (left, right),
        90,
    )
    return document(width, height, "", style, f"<defs>{defs}</defs>{body}")


def seal(name: str, glyph: str, pair: tuple, theme: dict) -> str:
    first, second = pair
    lobes, strands, swing, overtone, phase = 17, 3, 4.7, 0.4, 5.07583
    radius = 38.4
    samples = lobes * 12
    ring = ["", ""]
    for strand in range(strands):
        offset = TAU * strand / strands + phase
        points = []
        for index in range(samples):
            angle = TAU * index / samples
            reach = radius + swing * (
                math.sin(lobes * angle + offset) + overtone * math.sin(2 * lobes * angle - offset)
            )
            points.append((48 + reach * math.cos(angle), 48 + reach * math.sin(angle)))
        colour = blend(first, second, strand / (strands - 1))
        ring[strand % 2] += f'<path stroke="{colour}" d="{closed_spline(points)}"/>'
    inner = radius - swing * (1 + overtone) - 3.4
    style = (
        ".a,.b{transform-origin:48px 48px}"
        f".a{{animation:turn {CLOCK}s steps({30 * CLOCK}) infinite}}"
        f".b{{animation:turn {CLOCK}s steps({30 * CLOCK}) infinite reverse}}"
        f"@keyframes turn{{to{{transform:rotate({n(360 / lobes, 3)}deg)}}}}"
    )
    marks = "".join(f'<path d="{path}"/>' for path in SEAL_GLYPHS[glyph])
    body = (
        f'<g stroke-width="1.15"><g class="a">{ring[0]}</g><g class="b">{ring[1]}</g>'
        f'<circle cx="48" cy="48" r="{n(inner)}" stroke="{blend(first, second, 0.5)}" stroke-width=".7" '
        'opacity=".55"/></g>'
        f'<g stroke="{theme["fg"]}" stroke-width="3" stroke-linecap="round" stroke-linejoin="round">{marks}</g>'
    )
    return document(96, 96, f"{name} seal", style, body)


def icon(name: str, theme: dict) -> str:
    spec = ICONS[name]
    delay = list(ICONS).index(name) * -CLOCK / 8
    style = (
        f".c{{stroke-dasharray:.16 .84;animation:trace {CLOCK // 2}s steps({15 * CLOCK}) {n(delay)}s infinite}}"
        "@keyframes trace{from{stroke-dashoffset:1}to{stroke-dashoffset:0}}"
    )
    base = "".join(f'<path d="{path}"/>' for path in spec["base"])
    accent = "".join(f'<path d="{path}"/>' for path in spec["accent"])
    body = (
        '<g stroke-width="2.7" stroke-linecap="round" stroke-linejoin="round">'
        f'<g stroke="{theme[spec["color"]]}">{base}</g>'
        f'<g stroke="{theme[spec["accent_color"]]}">{accent}'
        f'<path class="c" pathLength="1" stroke-width="3.3" d="{max(spec["base"], key=len)}"/></g></g>'
    )
    return document(48, 48, name, style, body)


def main() -> None:
    font = Font(Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_FONT)
    for mode, theme in THEMES.items():
        folder = OUT / mode
        folder.mkdir(parents=True, exist_ok=True)
        house = (theme["lime"], theme["teal"], theme["azure"])
        files = {
            "hero": hero(font, theme, house, "Hidden Space", "Software you can host, read and trust.", "start"),
            "tide": tide(theme, house),
        }
        for repository, name, tagline, palette in BANNERS:
            files[f"hero-{repository.lower()}"] = hero(font, theme, palette[mode], name, tagline)
            files[f"tide-{repository.lower()}"] = tide(theme, palette[mode])
        for name, glyph, palette in PROJECTS:
            files[f"seal-{name.lower()}"] = seal(name, glyph, palette[mode], theme)
        for name in ICONS:
            files[f"icon-{name}"] = icon(name, theme)
        for stale in folder.glob("*.svg"):
            if stale.stem not in files:
                stale.unlink()
        for name, content in files.items():
            target = folder / f"{name}.svg"
            target.write_text(content, encoding="utf-8", newline=chr(10))
            print(f"{target.relative_to(ROOT)}  {len(content) / 1024:.1f} kB")


if __name__ == "__main__":
    main()
