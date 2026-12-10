# Scritte in maiuscolo con Montserrat: ogni lettera messa al centro della lettera originale,
# altezza, linea di base, inclinazione e peso comuni, scelti confrontando con l'originale.
import numpy as np, sys, io, json
from PIL import Image
from scipy import ndimage as ndi
import cairosvg
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.boundsPen import BoundsPen
base = sys.argv[1]
WGRID = [int(sys.argv[2])] if len(sys.argv) > 2 else range(450, 901, 50)
FONT = f'{base}/font/Montserrat[wght].ttf'
X0, Y0, X1, Y1 = 140, 300, 500, 348; S = 8
TEXT = 'PIZZASTREETFOODAMORE'
CX = [156, 167.5, 179, 193, 207, 255, 267, 281, 293, 306, 320, 342, 357, 371, 385, 430, 446, 462, 476, 489]
a = np.asarray(Image.open(f'{base}/originale.jpg').convert('RGB').crop((0, 0, 595, 428))).astype(float)
up = np.asarray(Image.fromarray(a[Y0:Y1, X0:X1].astype(np.uint8)).resize(((X1-X0)*S, (Y1-Y0)*S), Image.BICUBIC)).astype(float)
Lr = up.mean(2); H, W = Lr.shape
_r = np.load(f'{base}/ritagli/maschere_grezze.npz')
_alt = ndi.binary_dilation(_r['logo'] | _r['slogan'], iterations=1)[Y0:Y1, X0:X1]
own = np.asarray(Image.fromarray((~_alt).astype(np.uint8)*255).resize((W, H), Image.NEAREST)) > 0
R_, G_ = up[..., 0], up[..., 1]
letter = (Lr > 140) & own & ~((R_ - G_) > 45)
# alto/basso di ogni lettera (colonna centrale +-3px), per linea di base e altezza
tops, bots = [], []
for cx in CX:
    xa, xb = int((cx-3-X0)*S), int((cx+3-X0)*S)
    ys = np.nonzero(letter[:, xa:xb].any(1))[0]
    tops.append(ys.min()); bots.append(ys.max())
cxs = (np.array(CX) - X0)*S
kb = np.polyfit(cxs, bots, 1); kt = np.polyfit(cxs, tops, 1)
ANG = np.arctan(kb[0])
cap0 = np.mean(np.polyval(kb, cxs) - np.polyval(kt, cxs))*np.cos(ANG)
print(f'inclinazione {np.degrees(ANG):.2f} gradi, altezza maiuscole {cap0/S:.2f}px')
_f = {}
def font(w):
    w = int(round(w/25)*25)
    if w not in _f: _f[w] = instancer.instantiateVariableFont(TTFont(FONT), {'wght': w})
    return _f[w]
def path(wght, cap, dy=0, dxs=None, sxs=None, only=None):
    f = font(wght); gs = f.getGlyphSet(); cmap = f.getBestCmap(); sc = cap/f['OS/2'].sCapHeight
    ca, sa = np.cos(ANG), np.sin(ANG); pen = SVGPathPen(gs)
    for i, (ch, cx) in enumerate(zip(TEXT, cxs)):
        if only is not None and i != only: continue
        g = gs[cmap[ord(ch)]]; bp = BoundsPen(gs); g.draw(bp); xmin, _, xmax, _ = bp.bounds
        sx = sxs[i] if sxs is not None else 1.0
        gcx = (xmin + xmax)/2*sc*sx
        cxi = cx + (dxs[i] if dxs is not None else 0)
        by = np.polyval(kb, cxi) + 0.5*S + dy        # linea base (sotto il bordo del pixel)
        # centro lettera sulla linea base -> origine glifo
        ox = cxi - ca*gcx; oy = by - sa*gcx
        g.draw(TransformPen(pen, (ca*sc*sx, sa*sc*sx, sa*sc, -ca*sc, ox, oy)))
    return pen.getCommands()
def render(d):
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}"><path d="{d}" fill="#fff"/></svg>'
    return np.asarray(Image.open(io.BytesIO(cairosvg.svg2png(bytestring=svg.encode()))).convert('RGBA'))[..., 3] > 127
tgt = (Lr > 140) & own & ~((R_ - G_) > 45)
def iou(d):
    r = render(d); return (r & tgt).sum()/(r | tgt).sum()
# finestra di ogni lettera: a metà strada dalle vicine
edges = [cxs[0] - 8*S] + [(cxs[i] + cxs[i+1])/2 for i in range(len(cxs)-1)] + [cxs[-1] + 8*S]
def iou_letter(i, w, c, dy, dx, sx):
    xa, xb = int(max(edges[i], 0)), int(min(edges[i+1], W))
    dxs = np.zeros(len(TEXT)); dxs[i] = dx; sxs = np.ones(len(TEXT)); sxs[i] = sx
    r = render(path(w, c, dy, dxs, sxs, only=i))[:, xa:xb]; t = tgt[:, xa:xb]
    return (r & t).sum()/max((r | t).sum(), 1)
best = (0,)
for w in WGRID:
    for c in (cap0 - 0.5*S, cap0):
        for dy in (-0.5*S, 0):
            v = np.mean([max(iou_letter(i, w, c, dy, 0.5*S, sx) for sx in (0.55, 0.65, 0.75)) for i in range(0, 20, 3)])
            if v > best[0]: best = (v, w, c, dy)
v, w, c, dy = best
print(f'peso {w}  maiuscole {c/S:.2f}px  linea base {dy/S:+.1f}px')
dxs = np.zeros(len(TEXT)); sxs = np.ones(len(TEXT))
for i in range(len(TEXT)):
    cand = [(iou_letter(i, w, c, dy, dx, sx), dx, sx) for dx in (-0.5*S, 0, 0.5*S, 1*S, 1.5*S, 2*S) for sx in (0.5, 0.56, 0.62, 0.68, 0.74, 0.8)]
    bv, dxs[i], sxs[i] = max(cand)
    print(f'  {TEXT[i]} compressione {sxs[i]:.2f} spostamento {dxs[i]/S:+.1f}px  sovrapposizione {bv*100:.0f}%')
v = iou(path(w, c, dy, dxs, sxs))
print(f'sovrapposizione totale {v*100:.1f}%')
json.dump({'S': S, 'X0': X0, 'Y0': Y0, 'wght': w, 'cap': c, 'dy': dy, 'dxs': dxs.tolist(), 'ang': float(np.degrees(ANG)),
           'kb': kb.tolist(), 'sxs': sxs.tolist(), 'd': path(w, c, dy, dxs, sxs)}, open(f'{base}/ritagli/tagline_fit.json', 'w'))
