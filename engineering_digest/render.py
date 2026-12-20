"""Mobile-size illustrated explainer. The first GIF frame also works as a poster."""
from functools import lru_cache
from io import BytesIO
import os
from pathlib import Path
import re

from PIL import Image, ImageDraw, ImageFont

from .icons import icon
from .models import Diagram

W, H = 960, 780
INK, SUBTLE, RULE, PAPER = "#101f35", "#63738a", "#cdd6e1", "#f9fafc"
# One accent per publication. The focus outline and step numbers also work without colour.
SERIES = {
    "One Concept a Day": ("ONE CONCEPT A DAY", "#1057cf", "#d9eaff", "#96c7ff"),
    "Engineering Digest": ("ENGINEERING DIGEST", "#006e62", "#c6f1e6", "#73eed0"),
    "Security Digest": ("SECURITY DIGEST", "#b44220", "#ffe3cc", "#ffb791"),
}
NO_START = "、。，．・？！：；）』」】〕〉》％)…?!:,.;ーっゃゅょぁぃぅぇぉッャュョァィゥェォ"
NO_END = "（『「【〔〈《("


@lru_cache(maxsize=100)
def font(size, bold=True):
    custom = os.getenv("DIGEST_BOLD_FONT_PATH" if bold else "DIGEST_FONT_PATH")
    candidates = [
        custom, os.getenv("DIGEST_FONT_PATH"),
        "/usr/share/fonts/opentype/noto/NotoSansCJK-" + ("Bold" if bold else "Regular") + ".ttc",
        "/System/Library/Fonts/ヒラギノ角ゴシック W" + ("6" if bold else "4") + ".ttc",
    ]
    for name in candidates:
        if name and Path(name).is_file():
            return ImageFont.truetype(name, size, index=0)
    raise OSError("Set DIGEST_FONT_PATH to a Japanese font")


def wrap(draw, text, f, width):
    """Keep punctuation with its neighbour and short Latin tokens together."""
    if "\n" in text:
        return [line for para in text.splitlines() for line in wrap(draw, para, f, width)]
    text = " ".join(text.split())
    lines = []
    while text:
        if draw.textlength(text, font=f) <= width:
            lines.append(text)
            break
        best = 0
        for i in range(1, len(text)):
            if draw.textlength(text[:i], font=f) > width:
                break
            if text[i] in NO_START or text[i-1] in NO_END:
                continue
            # Prefer whole words such as IPv6. Still allow splitting very long IDs.
            if best and re.fullmatch(r"[0-9a-zA-Z]{2}", text[i-1:i+1]):
                continue
            best = i
        if not best:
            raise ValueError("No safe line break")
        # Prefer a natural phrase boundary when the rest fits on one line.
        if best > 6 and draw.textlength(text[best:], font=f) <= width:
            candidates = [i for i in range(max(3, best//2), best+1)
                          if text[i] not in NO_START and text[i-1] not in NO_END
                          and draw.textlength(text[i:], font=f) <= width]
            for separators in ("、。！？", "をはがとのにでへも "):
                options = [i for i in candidates if text[i-1] in separators]
                if options:
                    best = min(options, key=lambda n: abs(len(text)/2 - n))
                    break
        # Avoid the orphan closing bracket / one-glyph line on small Discord previews.
        if len(text) - best == 1 and best > 2 and text[best-1] not in NO_START and text[best-2] not in NO_END:
            best -= 1
        lines.append(text[:best].rstrip())
        text = text[best:].lstrip()
    return lines


def block(draw, text, box, size, minimum, fill=INK, *, center=False, limit=2, prefer_single=False):
    x, y, w, h = box
    for s in range(size, minimum-1, -2):
        f = font(s)
        lines = wrap(draw, text, f, w)
        if prefer_single and len(lines) > 1 and s > 42:
            continue
        leading = int(s * 1.30)
        if len(lines) <= limit and (len(lines)-1)*leading+s <= h:
            break
    else:
        raise ValueError("Slide text does not fit")
    top = y + (h - (len(lines)-1)*leading) / 2
    for i, line in enumerate(lines):
        draw.text((x+w/2 if center else x, top+i*leading), line, font=f, fill=fill,
                  anchor="mm" if center else "lm")


def nodes(kind, n):
    # Return centre coordinates, illustration diameter, and label width.
    if kind == "architecture":
        peers = [(int(W*(i+.5)/(n-1)), 408) for i in range(n-1)]
        return [(W//2, 237), *peers], 96, 290
    return [(int(W*(i+.5)/n), 314) for i in range(n)], {2:188, 3:166, 4:138}[n], W//n-18


def connector(draw, a, b, size, ink):
    y = a[1]
    x1, x2 = a[0]+size//2+16, b[0]-size//2-16
    draw.line((x1, y, x2-3, y), fill=ink, width=5)
    draw.line((x2-16, y-14, x2-2, y, x2-16, y+14), fill=ink, width=5, joint="curve")
    return x1, x2, y


def scene(diagram, series, page=0):
    brand, accent, tint, light = SERIES.get(series, SERIES["One Concept a Day"])
    slide = Image.new("RGB", (W, H), PAPER)
    draw = ImageDraw.Draw(slide)
    count = len(diagram.notes)+1
    # Masthead and progress
    for i in range(3):
        x = 48 + i*14
        draw.rounded_rectangle((x, 47-i*7, x+9, 60), radius=3, fill=accent)
    draw.text((101, 46), brand, font=font(26), fill=accent, anchor="lm")
    if count > 1:
        for i in range(count):
            x = 801 - 47*(count-i)
            draw.rounded_rectangle((x, 43, x+38, 51), radius=4, fill=accent if i == page else RULE)
        draw.text((910, 46), f"{page+1:02} / {count:02}", font=font(26), fill=INK, anchor="rm")
    draw.line((48, 84, 912, 84), fill=RULE, width=2)
    grid, size, width = nodes(diagram.kind, len(diagram.labels))
    hub = diagram.kind == "architecture"
    block(draw, diagram.title, (45, 90, 870, 94 if hub else 118), 60, 32, prefer_single=True)
    if diagram.kind == "process":
        for i, (a, b) in enumerate(zip(grid, grid[1:])):
            connector(draw, a, b, size, accent if not page or page == i+1 else "#9eafc6")
    elif hub:
        # A shared bus is a connection, not a direction of travel.
        for i, (x, y) in enumerate(grid[1:], 1):
            draw.line((480, 281, 480, 345, x, 345, x, y-size//2),
                      width=5, fill=accent if page in (0, 1, i+1) else RULE, joint="curve")
    else:
        draw.line((480, 244, 480, 491), fill=RULE, width=3)

    for i, ((x, y), label) in enumerate(zip(grid, diagram.labels)):
        focused, active = i+1 == page, page in (0, i+1)
        r = size//2
        if focused:
            draw.ellipse((x-r-8, y-r-8, x+r+8, y+r+8), fill=tint, outline=accent, width=5)
        name = diagram.icons[i] if diagram.icons else "layers"
        glyph = icon(name, size, INK if active else SUBTLE, accent if active else SUBTLE,
                     tint if active else "#e8edf3")
        slide.paste(glyph, (x-r, y-r), glyph)
        if hub and i == 0:
            label_box = (550, 197, 365, 94)
        else:
            label_box = (x-width/2, 456 if hub else 416, width, 90 if hub else 112)
        block(draw, label, label_box, 38 if not hub else 36, 24,
              accent if focused else INK if active else SUBTLE, center=True, limit=3)

    # Stable position across slides. The poster alone explains the main idea.
    draw.rectangle((0, 552, W, H), fill=INK)
    marker = "ここがポイント" if page == 0 else f"{page:02}    {diagram.labels[page-1]}"
    draw.rounded_rectangle((50, 590, 80, 597), radius=3, fill=light)
    draw.text((97, 592), marker, font=font(29), fill=light, anchor="lm")
    note = diagram.notes[page-1] if page else diagram.caption
    block(draw, note, (48, 619, 864, 132), 43, 32, "#ffffff", limit=3)
    return slide


def png(image):
    out = BytesIO()
    image.save(out, format="PNG", optimize=True)
    return out.getvalue()


def render(diagram: Diagram, series="One Concept a Day") -> bytes:
    return png(scene(diagram, series))


def slideshow(diagram: Diagram, series: str) -> bytes:
    """Hold each caption for reading. Only a process gets moving data packets."""
    if not diagram.notes:
        return render(diagram, series)
    frames, durations = [], []
    grid, size, _ = nodes(diagram.kind, len(diagram.labels))
    accent = SERIES.get(series, SERIES["One Concept a Day"])[1]

    def append(frame, delay):
        frames.append(frame.quantize(colors=128, dither=Image.Dither.NONE))
        durations.append(delay)

    for page, note in enumerate([diagram.caption, *diagram.notes]):
        still = scene(diagram, series, page)
        append(still, max(3500, 900 + 100*len(note)))
        if diagram.kind == "process" and 0 < page < len(grid):
            # Keep all the static pixels (and palette) identical during the move.
            base = frames[-1]
            for step in range(1, 10):
                move = base.copy()
                d = ImageDraw.Draw(move)
                a, b = grid[page-1], grid[page]
                start, end = a[0]+size//2+5, b[0]-size//2-5
                x = round(start + (end-start)*step/10)
                y = a[1]
                d.rounded_rectangle((x-17,y-13,x+17,y+13), radius=7, fill=accent, outline=PAPER, width=3)
                frames.append(move)
                durations.append(70)
    out = BytesIO()
    frames[0].save(out, format="GIF", save_all=True, append_images=frames[1:],
                   duration=durations, loop=0, disposal=1, optimize=True)
    return out.getvalue()


def highlights(post, series):
    """Static slide for material without an honest sequence, comparison or diagram."""
    brand, accent, _, light = SERIES.get(series, SERIES["One Concept a Day"])
    im = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(im)
    d.text((48, 50), brand, font=font(28), fill=accent, anchor="lm")
    block(d, post.title, (45, 80, 870, 145), 58, 32, limit=3)
    for i, point in enumerate(post.points):
        y = 245+i*162
        d.line((48, y, 912, y), fill=RULE, width=2)
        d.rounded_rectangle((47,y+37,111,y+101), radius=15, fill=light)
        d.text((79, y+68), str(i+1), font=font(35), fill=INK, anchor="mm")
        block(d, point, (143, y+8, 765, 142), 38, 28, limit=4)
    return png(im)


def illustration(post, series):
    """Rendering errors must not prevent a text delivery."""
    import logging
    if post.diagram:
        try:
            return slideshow(post.diagram, series)
        except (ValueError, OSError):
            logging.warning("Slide animation unavailable, trying a still")
            try:
                return render(post.diagram, series)
            except (ValueError, OSError):
                pass
    try:
        return highlights(post, series)
    except (ValueError, OSError):
        logging.warning("No usable illustration, using the compact text layout")
        return None
