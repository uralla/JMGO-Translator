"""Render translated labels into a single frame, without splitting words."""
from functools import lru_cache
from pathlib import Path
from statistics import median
from PIL import Image, ImageDraw, ImageFont

FONT_PATHS = ('/System/Library/Fonts/Supplemental/Arial.ttf',
              '/System/Library/Fonts/Helvetica.ttc',
              '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf')

@lru_cache(maxsize=64)
def font(size):
    for path in FONT_PATHS:
        if Path(path).exists():
            try: return ImageFont.truetype(path, size)
            except OSError: pass
    return ImageFont.load_default(size=size)

def rect(row, w, h):
    x, y = round(row['x']*w), round(row['y']*h)
    return (x, y, x+max(1,round(row['w']*w)), y+max(1,round(row['h']*h)))

def overlaps(a,b):
    return a[0]<b[2] and a[2]>b[0] and a[1]<b[3] and a[3]>b[1]

def union(a,b):
    return (min(a[0],b[0]),min(a[1],b[1]),max(a[2],b[2]),max(a[3],b[3]))

def wrap(text, f, width):
    lines=[]; line=''
    for word in text.split():
        if f.getlength(word)>width: return None
        test=(line+' '+word).strip()
        if f.getlength(test)<=width: line=test
        else: lines.append(line); line=word
    if line: lines.append(line)
    return lines

def shorten(text,f,width):
    words=text.split(); out=''
    for word in words:
        test=(out+' '+word).strip()
        if f.getlength(test+'…')>width: break
        out=test
    return (out+'…') if out else ('…' if f.getlength('…')<=width else '')

def palette(im, box):
    x,y,r,b=box; w,h=im.size
    pts=[im.getpixel((max(0,min(w-1,xx)),max(0,min(h-1,yy))))
         for xx in (x-3,(x+r)//2,r+3) for yy in (y-3,b+3)]
    rgb=tuple(round(median(p[i] for p in pts)) for i in range(3))
    light=.2126*rgb[0]+.7152*rgb[1]+.0722*rgb[2]>155
    if light: return tuple(max(195,c) for c in rgb), (20,24,30)
    return tuple(min(85,c) for c in rgb), (248,249,250)

def render(frame, items, all_rows):
    """Return composited RGB image and hit regions (native image coordinates)."""
    im=frame.copy(); w,h=im.size; draw=ImageDraw.Draw(im)
    boxes=[(r,rect(r,w,h)) for r in all_rows]
    placed=[]; hits=[]
    for row,text,source in sorted(items,key=lambda q:(q[0]['y'],q[0]['x'])):
        if not text or text==source: continue
        text=' '.join(text.split())
        if not text: continue
        x,y,r,b=orig=rect(row,w,h); th=b-y; tw=r-x
        if not (0<=x<r<=w and 0<=y<b<=h): continue
        pad=max(2,round(h*.003)); center=(x+r)/2; mid=(y+b)/2
        # All OCR boxes reserve their space, even untranslated labels.
        others=[ob for rr,ob in boxes if rr is not row]
        peers=[ob for ob in others if abs((ob[1]+ob[3])/2-mid)<max(th,ob[3]-ob[1])*.8]
        near=[ob for ob in peers if abs((ob[0]+ob[2])/2-center)<w*.23]
        grid=len(near)>=2 and tw<w*.11
        left=max(0,x-pad); right=min(w,max(r+pad,x+int(w*.22)))
        if grid:
            left=max(0,int(center-w*.065)); right=min(w,int(center+w*.065))
            for ob in near:
                c=(ob[0]+ob[2])/2
                if c<center: left=max(left,int((c+center)/2)+pad,ob[2]+pad)
                elif c>center: right=min(right,int((c+center)/2)-pad,ob[0]-pad)
            left=min(left,x-pad); right=max(right,r+pad)
        else:
            for ob in peers:
                if ob[0]>=r: right=min(right,ob[0]-pad)
        left=max(0,left); right=min(w,right)
        if right-left<tw: left=max(0,x-pad); right=min(w,r+pad)
        maxwidth=right-left-2*pad
        if maxwidth<8:
            hits.append((orig,source,text)); continue
        # Similar-height OCR labels share a reference font size.
        comparable=[ob[3]-ob[1] for _,ob in boxes
                    if .8*th <= ob[3]-ob[1] <= 1.25*th]
        common=median(comparable) if comparable else th
        ideal=max(12,min(round(h*.036),round(common*.94)))
        minimum=min(ideal,max(12,round(h*.017)))
        def candidate(lines,f):
            lineh=max(1,round(f.size*1.14)); textw=max(f.getlength(s) for s in lines)
            tx=max(left+pad,min(int(center-textw/2) if grid else x,right-pad-int(textw+1)))
            ty=round(mid-lenh(lines,lineh)/2)
            area=union(orig,(tx-pad,ty-pad,round(tx+textw)+pad,ty+lenh(lines,lineh)+pad))
            area=(max(0,area[0]),max(0,area[1]),min(w,area[2]),min(h,area[3]))
            if any(overlaps(area,ob) for ob in others+placed): return None
            return area,tx,ty,lineh
        choice=None
        # Prefer full words at the common size over unnecessarily small type.
        for n in range(ideal,minimum-1,-1):
            f=font(n); lines=wrap(text,f,maxwidth)
            if lines and len(lines)<=2:
                c=candidate(lines,f)
                if c: choice=(lines,f,c); break
        if not choice:
            f=font(minimum); short=shorten(text,f,maxwidth)
            if short:
                c=candidate([short],f)
                if c: choice=([short],f,c)
        if not choice:
            hits.append((orig,source,text)); continue
        lines,f,(area,tx,ty,lineh)=choice
        bg,fg=palette(frame,orig)
        draw.rounded_rectangle(area,radius=max(1,pad),fill=bg)
        for i,line in enumerate(lines):
            draw.text((tx,ty+i*lineh+lineh/2),line,font=f,fill=fg,anchor='lm')
        placed.append(area); hits.append((area,source,text))
    return im,hits

def lenh(lines,lineh): return len(lines)*lineh
