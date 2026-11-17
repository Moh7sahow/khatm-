"""Build the Khatm logo files (text converted to outlines, so no fonts are needed to view them).

Usage: python build_logo.py <fonts_dir> <out_dir>
  fonts_dir must contain Aref+Ruqaa.ttf (700) and IBM+Plex+Sans+Arabic.ttf (400).

Outputs:
  khatm-logo-gold.svg          gold mark for dark backgrounds (transparent)
  khatm-logo-gold-tagline.svg  same, with the tagline
  khatm-logo-ink.svg           dark mark for light backgrounds (transparent)
  khatm-logo-ink-tagline.svg
  khatm-icon.svg               square app icon
"""
from __future__ import annotations

import sys
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

WORD = "ختم"
TAGLINE = "خَتمه من خيطه"


def text_path(font_file: Path, text: str, size: float, x_center: float, baseline: float) -> str:
    """Shape Arabic text with HarfBuzz and return one SVG path 'd', centred on x_center."""
    blob = hb.Blob.from_file_path(str(font_file))
    face = hb.Face(blob)
    font = hb.Font(face)
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(font, buf, {})
    tt = TTFont(str(font_file))
    upem = tt["head"].unitsPerEm
    scale = size / upem
    glyph_set = tt.getGlyphSet()
    order = tt.getGlyphOrder()
    total = sum(p.x_advance for p in buf.glyph_positions)
    pen = SVGPathPen(glyph_set)
    x = 0
    for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
        name = order[info.codepoint]
        ox = x_center + (x + pos.x_offset - total / 2) * scale
        oy = baseline - pos.y_offset * scale
        glyph_set[name].draw(TransformPen(pen, (scale, 0, 0, -scale, ox, oy)))
        x += pos.x_advance
    return pen.getCommands()


DEFS = """
  <defs>
    <linearGradient id="silver" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#FFFFFF"/><stop offset=".5" stop-color="#D5D8DD"/><stop offset="1" stop-color="#8F959D"/>
    </linearGradient>
    <linearGradient id="threadG" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="#B98F36"/><stop offset="1" stop-color="#F3DC98"/>
    </linearGradient>
    <pattern id="satin" width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(-50)">
      <rect width="5" height="5" fill="#A6842D"/><rect width="3.2" height="5" fill="#DDBB68"/><rect width="1.1" height="5" fill="#F7E6AE"/>
    </pattern>
    <pattern id="satinInk" width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(-50)">
      <rect width="5" height="5" fill="#0d0c0b"/><rect width="3.2" height="5" fill="#26221d"/><rect width="1.1" height="5" fill="#3a342c"/>
    </pattern>
    <g id="needle">
      <path d="M0,0 L-14,-2.2 L-96,-4.2 Q-104,0 -96,4.2 L-14,2.2 Z" fill="url(#silver)"/>
      <ellipse cx="-90" cy="0" rx="5.5" ry="1.6" fill="#0c0b0a"/>
    </g>
  </defs>"""

THREAD = """
  <path d="M224,338 C232,380 300,392 360,384" fill="none" stroke="{c}" stroke-width="3.4" stroke-linecap="round"/>
  <path d="M360,384 C420,376 470,372 520,356" fill="none" stroke="{c}" stroke-width="3.4" stroke-linecap="round" stroke-dasharray="14 9"/>
  <path d="M520,356 C556,344 572,318 584,300" fill="none" stroke="{c}" stroke-width="3.4" stroke-linecap="round"/>
  <g transform="translate(653,242) rotate(-40)"><use href="#needle"/></g>"""


def mark(word_d: str, ink: bool) -> str:
    if ink:
        return THREAD.format(c="#B48C35") + f'\n  <path d="{word_d}" fill="url(#satinInk)"/>'
    return (THREAD.format(c="url(#threadG)")
            + f'\n  <path d="{word_d}" fill="none" stroke="#4d3b12" stroke-width="7" stroke-linejoin="round"/>'
            + f'\n  <path d="{word_d}" fill="url(#satin)"/>')


def svg(view: str, w: int, h: int, body: str) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
            f'width="{w}" height="{h}" viewBox="{view}">{DEFS}\n{body}\n</svg>\n')


def main(fonts: str, out_dir: str) -> None:
    fd, out = Path(fonts), Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    word = text_path(fd / "Aref+Ruqaa.ttf", WORD, 240, 350, 260)
    tag = text_path(fd / "IBM+Plex+Sans+Arabic.ttf", TAGLINE, 30, 430, 452)
    for ink in (False, True):
        name = "ink" if ink else "gold"
        tag_color = "#8a6d2b" if ink else "#CDB57A"
        (out / f"khatm-logo-{name}.svg").write_text(svg("184 -45 494 450", 988, 900, mark(word, ink)), encoding="utf-8")
        (out / f"khatm-logo-{name}-tagline.svg").write_text(
            svg("184 -45 494 520", 988, 1040, mark(word, ink) + f'\n  <path d="{tag}" fill="{tag_color}"/>'),
            encoding="utf-8")
    # icon: the word inside a dashed thread ring that the needle closes
    icon_word = text_path(fd / "Aref+Ruqaa.ttf", WORD, 96, 150, 190.5)
    icon = f"""
  <rect x="10" y="10" width="280" height="280" rx="64" fill="#121110"/>
  <path d="M202,59.9 A104,104 0 1 1 150,46" fill="none" stroke="url(#threadG)" stroke-width="3" stroke-dasharray="12 8" stroke-linecap="round"/>
  <path d="{icon_word}" fill="none" stroke="#4d3b12" stroke-width="2.8" stroke-linejoin="round"/>
  <path d="{icon_word}" fill="url(#satin)"/>
  <g transform="translate(199.5,46) scale(.55)"><use href="#needle"/></g>"""
    (out / "khatm-icon.svg").write_text(svg("0 0 300 300", 1024, 1024, icon), encoding="utf-8")
    print("wrote", sorted(p.name for p in out.glob("*.svg")))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
