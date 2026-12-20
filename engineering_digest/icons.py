"""Original duotone pictograms in a 100-unit grid."""
from functools import lru_cache

from PIL import Image, ImageDraw


@lru_cache(maxsize=60)
def icon(name, size, ink, accent, tint):
    image = Image.new("RGBA", (400, 400))
    pen = ImageDraw.Draw(image)
    white = "#ffffff"

    def box(rect, fill=white, radius=5, stroke=ink):
        pen.rounded_rectangle(tuple(4*i for i in rect), radius*4, fill=fill, outline=stroke, width=15)

    def circle(x, y, r, fill=white, stroke=ink):
        pen.ellipse(((x-r)*4, (y-r)*4, (x+r)*4, (y+r)*4), fill=fill, outline=stroke, width=15)

    def line(*coords, color=ink, width=4):
        pen.line(tuple(4*i for i in coords), fill=color, width=4*width, joint="curve")

    def arc(rect, start, end, color=ink):
        pen.arc(tuple(4*i for i in rect), start, end, fill=color, width=16)

    def poly(*coords, fill=tint):
        pen.polygon(tuple(4*i for i in coords), fill=fill)
        line(*coords, *coords[:2])

    def tick(x, y, color=ink):
        line(x-11, y, x-3, y+8, x+12, y-9, color=color, width=5)

    if name == "laptop":
        box((15, 16, 85, 72), tint, 7)
        line(25, 29, 75, 29)
        circle(31, 23, 2, accent, None)
        line(33, 41, 41, 48, 33, 55, color=accent)
        line(47, 55, 62, 55, color=accent)
        poly(6, 69, 94, 69, 87, 81, 13, 81, fill=white)
        line(42, 74, 58, 74)
    elif name == "router":
        for x in (20, 80):
            line(x, 53, x, 27)
            circle(x, 26, 3, ink, None)
        circle(50, 41, 4, accent, None)
        for r in (15, 26):
            arc((50-r, 41-r, 50+r, 41+r), 218, 322, accent)
        box((7, 51, 93, 80), tint, 7)
        for x in (21, 33, 45):
            circle(x, 65, 3, accent, None)
        line(64, 65, 79, 65)
        line(19, 81, 19, 86, 29, 86, 29, 81)
        line(71, 81, 71, 86, 81, 86, 81, 81)
    elif name == "server":
        for y in (13, 40, 67):
            box((14, y, 86, y+21), tint if y != 40 else white)
            circle(26, y+10, 3, accent, None)
            line(55, y+10, 74, y+10)
    elif name == "database":
        for y in (57, 36, 15):
            pen.ellipse((72, 4*(y+9), 328, 4*(y+31)), fill=tint, outline=ink, width=15)
            pen.rectangle((72, 4*y, 328, 4*(y+19)), fill=tint)
            for x in (20, 80):
                line(x, y, x, y+21)
            circle(68, y+18, 3, accent, None)
        pen.ellipse((72, 24, 328, 112), fill=white, outline=ink, width=15)
    elif name == "cloud":
        for fill, margin in ((ink, 0), (tint, 4)):
            for x, y, r in ((28, 56, 22), (51, 43, 28), (75, 58, 20)):
                circle(x, y, r-margin, fill, None)
            pen.rectangle((112, 200, 300, 4*(78-margin)), fill=fill)
        line(39, 53, 50, 42, 61, 53, color=accent)
        line(50, 42, 50, 66, color=accent)
    elif name == "mail":
        box((8, 21, 92, 79), tint, 7)
        line(10, 76, 39, 48)
        line(90, 76, 61, 48)
        poly(10, 25, 90, 25, 50, 56, fill=white)
        circle(82, 24, 12, accent, white)
    elif name == "file":
        poly(21, 10, 63, 10, 80, 27, 80, 90, 21, 90)
        line(60, 10, 60, 30, 79, 30)
        for y, x in ((43, 69), (56, 69), (69, 56)):
            line(32, y, x, y, color=accent)
    elif name == "code":
        box((8, 14, 92, 85), tint, 8)
        line(9, 32, 91, 32)
        for x in (19, 28, 37):
            circle(x, 23, 2, ink, None)
        line(36, 47, 23, 58, 36, 69)
        line(64, 47, 77, 58, 64, 69)
        line(45, 74, 55, 43, color=accent)
    elif name == "branch":
        line(29, 26, 29, 74, width=6)
        line(29, 67, 71, 42, 71, 28, width=6)
        for x, y in ((29, 20), (29, 80), (71, 20)):
            circle(x, y, 11, tint if x==29 else accent)
    elif name == "lock":
        arc((27, 9, 73, 55), 180, 360)
        line(29, 30, 29, 40)
        line(71, 30, 71, 40)
        box((17, 38, 83, 88), tint, 8)
        circle(50, 58, 6, accent, None)
        line(50, 62, 50, 73, color=accent, width=6)
    elif name == "shield":
        poly(50, 8, 84, 21, 83, 52, 73, 73, 50, 91, 27, 73, 17, 52, 16, 21)
        tick(50, 46, accent)
    elif name == "person":
        circle(50, 30, 19, white)
        box((16, 56, 84, 86), tint, 14)
        line(34, 73, 34, 85)
        line(66, 73, 66, 85)
    elif name == "search":
        line(60, 60, 87, 87, width=12)
        line(60, 60, 86, 86, color=accent, width=5)
        circle(41, 41, 31, tint)
        arc((22, 22, 60, 60), 183, 268, accent)
    elif name == "alert":
        poly(50, 9, 94, 85, 6, 85)
        line(50, 36, 50, 59, color=accent, width=7)
        circle(50, 71, 4, accent, None)
    elif name == "check":
        circle(50, 50, 39, tint)
        line(29, 50, 45, 65, 72, 34, color=accent, width=7)
    elif name == "chip":
        for x in (33, 50, 67):
            line(x, 7, x, 93)
            line(7, x, 93, x)
        box((17, 17, 83, 83), tint, 9)
        box((33, 33, 67, 67), white, 5, accent)
    elif name == "globe":
        circle(50, 50, 40, tint)
        pen.ellipse((125, 42, 275, 358), outline=ink, width=13)
        line(12, 50, 88, 50)
        line(18, 29, 82, 29)
        line(18, 71, 82, 71)
        circle(67, 32, 9, accent, white)
    elif name == "key":
        poly(39, 53, 52, 39, 90, 77, 90, 89, 75, 89, 73, 80, 64, 80, 64, 73, 57, 73)
        circle(33, 33, 25, tint)
        circle(28, 28, 8, white, accent)
    elif name == "clock":
        circle(50, 50, 40, tint)
        line(50, 22, 50, 50, 68, 60)
        circle(50, 50, 5, accent, None)
    else:
        for y in (46, 28, 10):
            poly(50, y, 91, y+20, 50, y+40, 9, y+20, fill=tint if y != 28 else white)
    return image.resize((size, size), Image.Resampling.LANCZOS)
