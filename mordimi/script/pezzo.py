# Pezzi semplici (corona, cuore, scritte): crema/rosso tracciati + ombra reale dall'originale.
# uso: pezzo.py BASE NOME OUT.svg [piena]
import numpy as np, sys
from PIL import Image
from scipy import ndimage as ndi
base, nome, out = sys.argv[1:4]
PIENA = len(sys.argv) > 4 and sys.argv[4] == 'piena'
sys.path.insert(0, base + '/script')
from vettore import *
S = 6
CFG = {  # nome: (pezzo nelle maschere grezze, margine, area minima 1x, contorno nero 1x)
    'corona':  ('corona', 14, 40, 0),
    'cuore':   ('cuore', 14, 40, 0),
    'tagline': ('tagline', 10, 3, 0),
    'slogan':  ('slogan', 12, 6, 0),
}
key, M, AMIN, OUTW = CFG[nome]
raw = np.load(f'{base}/ritagli/maschere_grezze.npz')
names = ['logo', 'corona', 'cuore', 'tagline', 'slogan', 'cuoricino']
ys, xs = np.nonzero(raw[key])
X0, Y0 = max(xs.min()-M, 0), max(ys.min()-M, 0)
X1, Y1 = min(xs.max()+M+1, 595), min(ys.max()+M+1, 428)
src = Image.open(f'{base}/originale.jpg').convert('RGB').crop((X0, Y0, X1, Y1))
W, H = src.width*S, src.height*S
up = ndi.median_filter(np.asarray(src.resize((W, H), Image.BICUBIC)).astype(float), size=(5, 5, 1))
R, G, B = up[..., 0], up[..., 1], up[..., 2]; L = up.mean(2)

# appartenenza: ogni pixel va al pezzo più vicino
code = np.zeros(raw['logo'].shape, np.int8) - 1
for i, k in enumerate(names): code[raw[k]] = i
_, (iy, ix) = ndi.distance_transform_edt(code < 0, return_indices=True)
own1 = code[iy, ix] == names.index(key)
def to_up(a, mode=Image.BILINEAR):
    return np.asarray(Image.fromarray(a[Y0:Y1, X0:X1].astype(np.float32)).resize((W, H), mode))
own = to_up(own1.astype(float)) > 0.5

cream = (L > 120) & (B > 85) & own
rg = ndi.gaussian_filter(R - G, S/2)
red = (rg > 35) & (R > 90) & own & ~cream
def clean(m):
    m = ndi.binary_closing(m, disk(S//2))
    m = fill_small_holes(m, 3*S*S)
    return remove_small(m, AMIN*S*S)
cream, red = clean(cream), clean(red)
elems = cream | red

# ombra reale
# ombra: modello "forma spostata e sfumata" adattato all'ombra dell'originale
_bg = np.load(f'{base}/ritagli/ombra_1x.npz')['bg'][Y0:Y1, X0:X1]
_L1 = ndi.median_filter(np.asarray(src).astype(float).mean(2), 3)
ratio1 = _L1 / (_bg + 1e-6)          # senza sfocatura: non schiarisce vicino al tratto
e1 = np.asarray(Image.fromarray(elems.astype(np.uint8)*255).resize((X1-X0, Y1-Y0), Image.BOX)) / 255.0
dark = np.clip(1 - ratio1, 0, 1)
_dd = ndi.distance_transform_edt(e1 < 0.5)
fitmask = (e1 < 0.02) & (own1[Y0:Y1, X0:X1]) & (_dd >= 1.5) & (_dd < 12)
best = None
for sg in (1.0, 1.5, 2.0, 2.5, 3.5, 5.0):
    for dx in range(-1, 11):
        for dy in range(-1, 11):
            mdl = ndi.gaussian_filter(ndi.shift(e1, (dy, dx), order=1), sg)
            v = mdl[fitmask]; dv = dark[fitmask]
            k = max((v*dv).sum() / ((v*v).sum() + 1e-9), 0)
            err = ((k*v - dv)**2).sum()
            if best is None or err < best[0]: best = (err, sg, dx, dy, k)
_, sg, dx, dy, k = best
print('ombra: sfumatura', sg, 'spostamento', dx, dy, 'intensita', round(k, 2))
e_up = elems.astype(float)
mdl = k*ndi.gaussian_filter(ndi.shift(e_up, (dy*S, dx*S), order=0), sg*S)
rat = 1 - mdl
vuoti = ndi.binary_fill_holes(elems) & ~elems
P = lambda m, sg_, e=0.45: trace(smooth_mask(m, sg_), eps=e)
layers = []
# 4 livelli: ogni fascia ha in media lo scurimento reale del modello
LIV = ((0.1, 0.2), (0.3, 0.4), (0.5, 0.62), (0.75, 0.85))   # (soglia, scurimento cumulato) in frazioni di k
prev = 0.0
for f, c in LIV:
    cum = min(c*k, 0.99); alpha = 1 - (1 - cum)/(1 - prev); prev = cum
    t = 1 - f*k
    m = (rat < t) & ~vuoti
    if PIENA and f < 0.45: continue
    if m.any(): layers.append((1.0 if PIENA else alpha, P(m | elems, 1.0*S, 0.6)))
own = np.ones_like(own)
d_cream = P(cream, 0.6*S) if cream.any() else ''
d_red = P(red, 0.6*S) if red.any() else ''
allm = elems | (rat < 1 - 0.1*k)
yy, xx = np.nonzero(allm); pad = 2*S
vx, vy = xx.min()-pad, yy.min()-pad; vw, vh = xx.max()+pad-vx, yy.max()+pad-vy
svg = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vx} {vy} {vw} {vh}" width="{vw/S*2:.0f}" height="{vh/S*2:.0f}">',
       f'<title>Mordimi - {nome}</title>',
       '<g id="ombra" fill="#000000" fill-rule="evenodd">' + ''.join(f'<path fill-opacity="{a:g}" d="{p}"/>' for a, p in layers) + '</g>']
if d_red: svg.append(f'<path id="rosso" fill="#8d2338" fill-rule="evenodd" d="{d_red}"/>')
if d_cream: svg.append(f'<path id="crema" fill="#f4e6d7" fill-rule="evenodd" d="{d_cream}"/>')
svg.append('</svg>')
open(out, 'w').write('\n'.join(svg)); print('ok', out)
