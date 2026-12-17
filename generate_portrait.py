#!/usr/bin/env python3
"""Develop source/tyler.jpg into the GitHub profile portrait.

A dim print of the photograph sits under an engraving drawn with
characters. Ink follows darkness and edges, measured from Menlo's
real coverage, so the face stays a face at README size.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "source" / "tyler.jpg"
OUT = ROOT / "assets"
FONT_PATH = "/System/Library/Fonts/Menlo.ttc"

# source/tyler.jpg is already the framed photograph: column, sky, Tyler.
COLS = 112

# A short ramp on purpose. A long one collapses a jacket into one unlucky letter.
INK = " .:-=+*#%@"
BG = (10, 11, 13)
PAPER = (236, 230, 218)
AMBER = (214, 164, 86)
STONE = (154, 148, 136)
DIM = (92, 88, 80)

BAYER = (
    (0, 8, 2, 10),
    (12, 4, 14, 6),
    (3, 11, 1, 9),
    (15, 7, 13, 5),
)


def font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_PATH, size, index=0)


def build_ramp(size: int) -> tuple[list[str], int, int]:
    f = font(size)
    advance = int(round(f.getlength("M")))
    ascent, descent = f.getmetrics()
    cell_h = ascent + descent
    samples: list[tuple[float, str]] = []
    for ch in dict.fromkeys(INK):
        plate = Image.new("L", (advance, cell_h), 0)
        ImageDraw.Draw(plate).text((0, 0), ch, font=f, fill=255)
        samples.append((sum(plate.tobytes()) / (advance * cell_h * 255), ch))
    samples.sort()
    ramp = [samples[0][1]]
    last = samples[0][0]
    for cov, ch in samples[1:]:
        if cov - last >= 0.015:
            ramp.append(ch)
            last = cov
    return ramp, advance, cell_h


def tracked(draw: ImageDraw.ImageDraw, text: str, xy: tuple[int, int], fnt, fill, extra: int) -> int:
    x, y = xy
    for ch in text:
        draw.text((x, y), ch, font=fnt, fill=fill)
        x += int(fnt.getlength(ch)) + extra
    return x


def engrave(src: Image.Image, cols: int) -> tuple[list[str], list[list[tuple[int, int, int]]], int, int]:
    ramp, cell_w, cell_h = build_ramp(12)
    rows = max(1, round(cols * (src.height / src.width) * (cell_w / cell_h)))
    prepared = ImageEnhance.Contrast(src).enhance(1.22)
    prepared = ImageEnhance.Sharpness(prepared).enhance(1.45)
    prepared = ImageEnhance.Color(prepared).enhance(0.92)
    small = prepared.resize((cols, rows), Image.Resampling.LANCZOS)
    gray = ImageOps.grayscale(small)
    # Local contrast so eyes, the smile, and the column flutes catch ink.
    blur = gray.filter(ImageFilter.GaussianBlur(radius=1.3))
    edges = gray.filter(ImageFilter.GaussianBlur(radius=0.6)).filter(ImageFilter.FIND_EDGES)
    gpx, epx, bpx = gray.load(), edges.load(), blur.load()

    color_px = prepared.resize((cols, rows), Image.Resampling.LANCZOS).load()
    levels = [i / (len(ramp) - 1) for i in range(len(ramp))]
    light_nib = PAPER
    dark_nib = (48, 34, 26)
    lines: list[str] = []
    colors: list[list[tuple[int, int, int]]] = []
    for y in range(rows):
        row_chars: list[str] = []
        row_colors: list[tuple[int, int, int]] = []
        for x in range(cols):
            lum = gpx[x, y] / 255
            edge = min(1.0, epx[x, y] / 170)
            r, g, b = color_px[x, y]
            # Skin stays a photograph. Marks only catch a hard edge (eye, smile, hairline).
            skin = (r - b) > 16 and r + 8 > g and 0.25 < lum < 0.82
            if skin and edge < 0.55:
                ink = 0.0
            elif lum > 0.68 and edge < 0.30:
                ink = 0.0
            else:
                dark = max(0.0, 0.42 - lum) * 1.2
                ink = min(0.72, dark * 0.55 + edge * 0.9)
            threshold = (BAYER[y % 4][x % 4] + 0.5) / 16
            target = min(1.0, max(0.0, ink + (threshold - 0.5) * 0.06))
            if target < 0.16:
                ch = " "
                color = light_nib
            else:
                idx = min(range(len(ramp)), key=lambda i: abs(levels[i] - target))
                ch = ramp[idx]
                color = light_nib if lum < 0.45 else dark_nib
            row_chars.append(ch)
            row_colors.append(color)
        lines.append("".join(row_chars))
        colors.append(row_colors)
    return lines, colors, cell_w, cell_h


def ghost(src: Image.Image, size: tuple[int, int]) -> Image.Image:
    """The face is the photograph. Only the corners fall off into the plate."""
    photo = src.resize(size, Image.Resampling.LANCZOS)
    photo = ImageEnhance.Color(photo).enhance(1.04)
    photo = ImageEnhance.Contrast(photo).enhance(1.06)
    w, h = photo.size
    px = photo.load()
    cx, cy = w * 0.42, h * 0.42
    for y in range(h):
        for x in range(w):
            dx = (x - cx) / (w * 0.95)
            dy = (y - cy) / (h * 0.95)
            v = max(0.78, 1 - 0.18 * (dx * dx + dy * dy))
            r, g, b = px[x, y]
            px[x, y] = (int(r * v), int(g * v), int(b * v))
    base = Image.new("RGB", size, BG)
    return Image.blend(base, photo, 0.97)


def render(
    src: Image.Image,
    lines: list[str],
    colors: list[list[tuple[int, int, int]]],
    cell_w: int,
    cell_h: int,
    caption: str,
    scan: int | None,
    caret: bool,
) -> Image.Image:
    cols, rows = len(lines[0]), len(lines)
    pad_x, header, footer = 26, 52, 44
    grid_w, grid_h = cols * cell_w, rows * cell_h
    W, H = grid_w + pad_x * 2, header + grid_h + footer
    plate = Image.new("RGB", (W, H), BG)
    plate.paste(ghost(src, (grid_w, grid_h)), (pad_x, header))
    d = ImageDraw.Draw(plate)
    label, tiny = font(15), font(12)

    tracked(d, "TYLER HUGHES", (pad_x, 18), label, PAPER, 4)
    right = "FRAME 001"
    rw = sum(int(label.getlength(c)) + 4 for c in right) - 4
    tracked(d, right, (W - pad_x - rw, 18), label, DIM, 4)

    ox, oy = pad_x, header
    arm = 16
    for cx, cy, sx, sy in (
        (ox - 4, oy - 4, 1, 1),
        (ox + grid_w + 4, oy - 4, -1, 1),
        (ox - 4, oy + grid_h + 4, 1, -1),
        (ox + grid_w + 4, oy + grid_h + 4, -1, -1),
    ):
        d.line([(cx, cy), (cx + sx * arm, cy)], fill=AMBER, width=1)
        d.line([(cx, cy), (cx, cy + sy * arm)], fill=AMBER, width=1)

    fnt = font(12)
    if scan is not None and 0 <= scan < grid_h:
        slit = Image.new("RGB", (grid_w, 3), (232, 214, 180))
        plate.paste(slit, (ox, oy + scan))

    for y, line in enumerate(lines):
        cy = oy + y * cell_h
        hot = scan is not None and abs((y * cell_h + cell_h / 2) - (scan or 0)) < cell_h * 1.4
        for x, ch in enumerate(line):
            if ch == " ":
                continue
            r, g, b = colors[y][x]
            if hot:
                r = min(255, int(r * 0.6 + PAPER[0] * 0.4))
                g = min(255, int(g * 0.6 + PAPER[1] * 0.4))
                b = min(255, int(b * 0.6 + PAPER[2] * 0.4))
            d.text((ox + x * cell_w, cy), ch, font=fnt, fill=(r, g, b))

    end = tracked(d, caption.upper(), (pad_x, header + grid_h + 16), tiny, STONE, 2)
    if caret:
        d.rectangle((end + 8, header + grid_h + 18, end + 16, header + grid_h + 30), fill=AMBER)
    return plate


def cards() -> None:
    """Project plates, same paper and amber as the portrait. One file per link."""
    specs = [
        ("01", "mycelium", "MYCELIUM", "Local-first context for coding agents.", "Index once. Hand the model a short packet.", "PYTHON"),
        ("02", "agentic", "AGENTIC", "A self-hosted platform for coding agents.", "LangGraph, Postgres, and a React cockpit.", "TYPESCRIPT"),
        ("03", "promptos", "PROMPTOS", "Routes a prompt to tools you already own.", "An Expo app and an Express API.", "TYPESCRIPT"),
        ("04", "android", "NIGHTLIFE", "Find a place, chat, and pass a ticket.", "Kotlin, Firebase, and a setup script.", "KOTLIN"),
    ]
    w, h = 400, 158
    title_f, body_f, idx_f = font(18), font(13), font(13)
    for num, slug, title, line1, line2, lang in specs:
        card = Image.new("RGB", (w, h), (16, 17, 20))
        d = ImageDraw.Draw(card)
        d.rectangle((0, 0, w - 1, h - 1), outline=(42, 40, 36))
        d.rectangle((0, 0, 3, h), fill=AMBER)
        tracked(d, num, (22, 18), idx_f, AMBER, 2)
        tracked(d, title, (22, 52), title_f, PAPER, 2)
        d.text((22, 88), line1, font=body_f, fill=STONE)
        d.text((22, 110), line2, font=body_f, fill=DIM)
        lang_w = sum(int(idx_f.getlength(c)) + 2 for c in lang)
        tracked(d, lang, (w - 18 - lang_w, 18), idx_f, DIM, 2)
        card.save(OUT / f"card-{slug}.png", optimize=True)


def tags() -> None:
    """Language and stack pills, same plate as the portrait."""
    groups = [
        ("LANGUAGES", ["Python", "TypeScript", "Kotlin", "Java", "C", "Swift"]),
        ("STACK", ["React", "Expo", "Firebase", "LangGraph", "Postgres", "Electron", "Node", "MCP"]),
    ]
    label_f, pill_f = font(12), font(13)
    pad_x, gap, row_h = 8, 8, 32
    max_w = 820
    label_w = 118
    plate = (16, 17, 20)
    edge = (58, 54, 46)

    def pill_width(text: str) -> int:
        return int(pill_f.getlength(text)) + 22

    rows: list[tuple[str, list[str]]] = []
    for label, items in groups:
        line: list[str] = []
        used = label_w
        for item in items:
            need = pill_width(item) + gap
            if line and used + need > max_w - pad_x:
                rows.append((label if not any(r[0] == label for r in rows) else "", line))
                line = [item]
                used = label_w + need
            else:
                line.append(item)
                used += need
        if line:
            rows.append((label if not any(r[0] == label for r in rows) else "", line))

    height = pad_x * 2 + row_h * len(rows) + gap * (len(rows) - 1)
    sheet = Image.new("RGB", (max_w, height), BG)
    draw = ImageDraw.Draw(sheet)
    y = pad_x
    for label, items in rows:
        if label:
            tracked(draw, label, (pad_x, y + 8), label_f, AMBER, 1)
        x = label_w
        for item in items:
            pw = pill_width(item)
            draw.rounded_rectangle((x, y, x + pw, y + row_h), radius=6, fill=plate, outline=edge)
            draw.text((x + 11, y + 8), item, font=pill_f, fill=PAPER)
            x += pw + gap
        y += row_h + gap
    sheet.save(OUT / "tags.png", optimize=True)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    src = Image.open(SRC).convert("RGB")
    lines, colors, cell_w, cell_h = engrave(src, COLS)
    (OUT / "portrait.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")

    captions = [
        "local models, on the machine",
        "agents that read less, know more",
        "systems, close to the metal",
        "small tools with a real job",
    ]
    grid_h = len(lines) * cell_h
    frames = []
    steps = 16
    for i in range(steps):
        frames.append(
            render(
                src,
                lines,
                colors,
                cell_w,
                cell_h,
                captions[(i // 4) % len(captions)],
                scan=int((i / steps) * (grid_h + 20)) - 8,
                caret=(i % 4) < 3,
            )
        )
    render(src, lines, colors, cell_w, cell_h, captions[0], scan=None, caret=True).save(
        OUT / "portrait.png", optimize=True
    )
    palette = frames[0].quantize(colors=256, method=Image.Quantize.MEDIANCUT)
    q = [f.quantize(palette=palette, dither=Image.Dither.NONE) for f in frames]
    q[0].save(
        OUT / "portrait.gif",
        save_all=True,
        append_images=q[1:],
        duration=240,
        loop=0,
        optimize=True,
        disposal=2,
    )
    cards()
    tags()
    still = frames[3]
    print(f"plate {still.size}  grid {len(lines[0])}x{len(lines)}  cell {cell_w}x{cell_h}")
    print(f"gif {(OUT / 'portrait.gif').stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
