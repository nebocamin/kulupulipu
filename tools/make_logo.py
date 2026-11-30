#!/usr/bin/env python3
"""Draws kulupulipu's logo files into kserver/web/ (developer tool, not needed to run the server).

The mark is two sitelen pona glyphs, the toki pona script: kulupu (group: three
small circles) written inside lipu (page: a sheet). The circles are joined like
mesh peers. The wordmark is set in Ubuntu Medium (Ubuntu Font Licence 1.0) and
turned into outlines, so no font is embedded or needed to show it.

Needs: pip install fonttools uharfbuzz, the Ubuntu font (fonts-ubuntu), and for
the PNG and ICO files playwright (chromium) and pillow.
    python tools/make_logo.py            svg files
    python tools/make_logo.py --raster   also icon-256.png and kulupulipu.ico
    python tools/make_logo.py --ynh ../kulupulipu_ynh/conf/logo.png   the YunoHost app logo
"""
import os
import sys

import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

HERE = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.join(HERE, "..", "kserver", "web")
FONT = os.environ.get("UBUNTU_FONT", "/usr/share/fonts/truetype/ubuntu/Ubuntu-M.ttf")

THEMES = {
    #        green (lipu)  purple (kulupu)  ground (fills, cut-outs)
    "dark": ("#9BE21F", "#A67BFF", "#0E1B26"),
    "light": ("#4F8A08", "#6A2FC0", "#F2F5F7"),
}


def mark(green, purple, ground, small=False):
    """In a 100 x 100 box. small: thicker, no mesh lines (16-32 px icons)."""
    w = 10.5 if small else 7.5
    # lipu: a sheet with its top right corner folded
    sheet = (f'<path d="M30 12H66L88 34V70Q88 88 70 88H30Q12 88 12 70V30Q12 12 30 12Z" fill="none" '
             f'stroke="{green}" stroke-width="{w}" stroke-linejoin="round"/>'
             f'<path d="M66 12V26Q66 34 74 34H88" fill="none" stroke="{green}" stroke-width="{w}" '
             f'stroke-linejoin="round" stroke-linecap="round"/>')
    # kulupu: three circles, one on top, two below
    pts = [(50, 35), (31, 66), (69, 66)] if not small else [(50, 39), (32, 65), (68, 65)]
    r = 9.5 if small else 7
    def link(a, b, gap=r + (w - 1.5) / 2 + 3):
        # from circle edge to circle edge, so nothing shows inside the rings
        dx, dy = b[0] - a[0], b[1] - a[1]
        d = (dx * dx + dy * dy) ** 0.5
        ux, uy = dx / d, dy / d
        return (f'<line x1="{a[0] + ux * gap:.2f}" y1="{a[1] + uy * gap:.2f}" '
                f'x2="{b[0] - ux * gap:.2f}" y2="{b[1] - uy * gap:.2f}"/>')
    lines = "" if small else (
        f'<g stroke="{purple}" stroke-width="3.2" stroke-linecap="round" opacity=".6">'
        + "".join(link(a, b) for a, b in ((pts[0], pts[1]), (pts[0], pts[2]), (pts[1], pts[2]))) + "</g>")
    if small:
        # rings blur at 16 px: solid dots
        dots = "".join(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{purple}"/>' for x, y in pts)
    else:
        dots = "".join(f'<circle cx="{x}" cy="{y}" r="{r}" fill="none" stroke="{purple}" stroke-width="{w - 1.5}"/>'
                       for x, y in pts)
    return sheet + lines + dots


def text_path(text, size, x0, baseline):
    """Ubuntu Medium outlines of text, shaped with HarfBuzz (kerning), as one SVG path."""
    blob = hb.Blob.from_file_path(FONT)
    face = hb.Face(blob)
    font = hb.Font(face)
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(font, buf, {"kern": True, "liga": True})
    tt = TTFont(FONT)
    gs = tt.getGlyphSet()
    order = tt.getGlyphOrder()
    scale = size / tt["head"].unitsPerEm
    pen = SVGPathPen(gs)
    x = 0
    for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
        name = order[info.codepoint]
        # font units, y up -> svg, y down
        t = TransformPen(pen, (scale, 0, 0, -scale, x0 + (x + pos.x_offset) * scale, baseline - pos.y_offset * scale))
        gs[name].draw(t)
        x += pos.x_advance
    return pen.getCommands(), x * scale


def words(green, purple, size, x0, baseline):
    """kulupu in the colour of the circles, lipu in the colour of the sheet."""
    a, wa = text_path("kulupu", size, x0, baseline)
    b, wb = text_path("lipu", size, x0 + wa, baseline)
    return f'<path d="{a}" fill="{purple}"/><path d="{b}" fill="{green}"/>', wa + wb


def write(name, svg):
    with open(os.path.join(WEB, name), "w", encoding="utf-8", newline="\n") as f:
        f.write(svg)


def build():
    for theme, (g, p, ground) in THEMES.items():
        text, width = words(g, p, 72, 120, 76)
        write(f"splash-{theme}.svg",
              f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {120 + width + 4:.0f} 100">'
              f'<title>kulupulipu</title>{mark(g, p, "none")}{text}</svg>\n')
        write(f"logo-{theme}.svg", f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
                                   f'<title>kulupulipu</title>{mark(g, p, "none")}</svg>\n')
    g, p, ground = THEMES["dark"]
    # icon.svg is the browser tab icon (16-32 px): the bold variant
    small, full = icon_svg(g, p, ground, small=True), icon_svg(g, p, ground)
    write("icon.svg", small)
    return small, full


def icon_svg(g, p, ground, small=False):
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128"><title>kulupulipu</title>'
            '<defs><radialGradient id="vg" cx="35%" cy="25%" r="90%"><stop offset="0" stop-color="#1b3446"/>'
            '<stop offset="1" stop-color="#0E1B26"/></radialGradient></defs>'
            '<rect width="128" height="128" rx="28" fill="url(#vg)"/>'
            f'<g transform="translate({6 if small else 14} {6 if small else 14}) scale({1.16 if small else 1.0})">'
            f'{mark(g, p, ground, small)}</g></svg>\n')


def render(svg, px):
    """An svg as a px x px RGBA image, drawn by chromium."""
    from PIL import Image
    from playwright.sync_api import sync_playwright
    svg = svg.replace("<svg ", f'<svg width="{px}" height="{px}" ', 1)
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        pg = b.new_page(viewport={"width": px, "height": px})
        pg.set_content(f'<html><body style="margin:0;background:transparent">{svg}</body></html>')
        path = os.path.join(WEB, ".render.png")
        pg.locator("svg").screenshot(path=path, omit_background=True)
        b.close()
    im = Image.open(path).convert("RGBA")
    os.remove(path)
    return im


def raster(small_svg, big):
    render(big, 256).save(os.path.join(WEB, "icon-256.png"))
    # small sizes from the simpler mark, the large ones from the full icon
    imgs = [render(small_svg, s) for s in (16, 24, 32)] + [render(big, s) for s in (48, 64, 128, 256)]
    imgs[-1].save(os.path.join(WEB, "kulupulipu.ico"), sizes=[im.size for im in imgs], append_images=imgs[:-1])


if __name__ == "__main__":
    small, full = build()
    if "--raster" in sys.argv:
        raster(small, full)
    if "--ynh" in sys.argv:
        # the app logo of the YunoHost package (webadmin, portal tile): 512 px PNG
        dest = sys.argv[sys.argv.index("--ynh") + 1]
        render(full, 512).save(dest, optimize=True)
        print("written", dest)
    print("written to", os.path.abspath(WEB))
