"""A reproducible monochrome infographic from validated diagram data."""
from io import BytesIO
from pathlib import Path
import os
from PIL import Image, ImageDraw, ImageFont
from .models import Diagram

FONT = os.getenv("DIGEST_FONT_PATH", "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc")
INK = "#17191b"
MUTED = "#525b63"
ACCENT = "#175d89"
BG = "#fafaf8"

def font(size):
    return ImageFont.truetype(FONT,size,index=0)

def wrap(draw, text, f, width):
    # Width-based wrapping works for Japanese without whitespace.
    lines=[]; line=""
    for c in text:
        if c == "\n":
            lines.append(line); line=""; continue
        if line and draw.textlength(line+c,font=f)>width:
            lines.append(line); line=c
        else:
            line+=c
    if line:
        lines.append(line)
    return lines

def block(draw, text, box, size, fill=INK, center=False, max_lines=None):
    x,y,w,h=box
    f=font(size)
    lines=wrap(draw,text,f,w)
    if max_lines is not None and len(lines)>max_lines:
        raise ValueError("Diagram text does not fit")
    leading=int(size*1.35)
    if len(lines)*leading>h:
        raise ValueError("Diagram text exceeds vertical bounds")
    y+= (h-len(lines)*leading)//2 if center else 0
    for line in lines:
        xx=x+(w-draw.textlength(line,font=f))/2 if center else x
        draw.text((xx,y),line,font=f,fill=fill,anchor="lt")
        y+=leading

def arrow(draw,x1,y1,x2,y2):
    draw.line((x1,y1,x2,y2),fill=ACCENT,width=5)
    if x1==x2 and y2>y1:
        draw.polygon([(x2,y2),(x2-10,y2-16),(x2+10,y2-16)],fill=ACCENT)

def render(diagram: Diagram) -> bytes:
    width=900
    n=len(diagram.labels)
    height=820 if diagram.kind=="process" else 660
    im=Image.new("RGB",(width,height),BG); d=ImageDraw.Draw(im)
    d.rectangle((0,0,width,8),fill=ACCENT)
    title_size=38
    while title_size>26 and len(wrap(d,diagram.title,font(title_size),790))>2:
        title_size-=2
    if len(wrap(d,diagram.title,font(title_size),790))==2 and len(wrap(d,diagram.title,font(title_size),790)[1])<=4:
        title_size=max(26,title_size-4)
    block(d,diagram.title,(55,38,790,130),title_size,max_lines=3)
    d.line((55,180,845,180),fill="#cbced0",width=2)
    def node(label,x,y,w,h):
        d.rounded_rectangle((x,y,x+w,y+h),radius=15,fill="#ffffff",outline="#828c94",width=3)
        size=31
        while size>20 and len(wrap(d,label,font(size),w-40))*int(size*1.35)>h-30:
            size-=1
        block(d,label,(x+20,y+15,w-40,h-30),size,center=True,max_lines=4)
    if diagram.kind=="process":
        spacing=112
        y=200+(4-n)*spacing//2
        for i, label in enumerate(diagram.labels):
            node(label,170,y,560,82)
            if i<n-1:
                arrow(d,450,y+82,450,y+spacing)
            y+=spacing
    elif diagram.kind=="comparison":
        node(diagram.labels[0],55,235,375,210)
        node(diagram.labels[1],470,235,375,210)
        d.text((450,340),"↔",font=font(40),fill=ACCENT,anchor="mm")
    else:
        count=n-1
        node(diagram.labels[0],270,205,360,95)
        w=240 if count==3 else 350
        space=(width-2*55-count*w)//max(count-1,1)
        for i,label in enumerate(diagram.labels[1:]):
            x=55+i*(w+space)
            cx=x+w//2
            d.line((450,300,450,345,cx,345,cx,380),fill=ACCENT,width=4)
            node(label,x,380,w,118)
    caption_y=height-145
    d.line((55,caption_y-12,845,caption_y-12),fill="#cbced0",width=2)
    block(d,diagram.caption,(55,caption_y,790,132),25,fill=MUTED,max_lines=3)
    out=BytesIO(); im.save(out,format="PNG",optimize=True)
    return out.getvalue()
