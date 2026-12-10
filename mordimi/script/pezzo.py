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
    'cuore':   ('cuore', 40, 40, 0),
    'tagline': ('tagline', 10, 3, 0),
    'slogan':  ('slogan', 12, 6, 0),
}
key, M, AMIN, OUTW = CFG[nome]
RAGGIO = 12   # px (1x) oltre i quali lo scuro è fondo, non ombra
SENZA_OMBRA = nome in ('cuore',)   # verificato: nell'originale il cuore non ha ombra (solo grana del fondo)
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
cool = cream & (R - B < 18) & (L > 150)
warm = remove_small(cream & ~cool, 10*S*S)
grey = cool & ~ndi.binary_dilation(warm, disk(int(1.2*S)))
grey = remove_small(ndi.binary_opening(grey, disk(S//3)), 2*S*S)
# tengo solo i segni grigi scelti (es. il trattino sotto la base della corona); la firma va tolta
SEGNI = {'corona': [(214, 82)]}.get(nome, [])
lab_g, _ = ndi.label(grey); keep_g = [0]
for (px, py) in SEGNI:
    yy_, xx_ = int((py - Y0)*S), int((px - X0)*S)
    win = lab_g[max(yy_-2*S, 0):yy_+2*S, max(xx_-2*S, 0):xx_+2*S]
    keep_g += list(np.unique(win[win > 0]))
grey = np.isin(lab_g, keep_g) & (lab_g > 0)
cream &= ~ndi.binary_dilation(grey, disk(S//3))
rg = ndi.gaussian_filter(R - G, S/2)
red = (rg > 35) & (R > 90) & own & ~cream
def clean(m):
    m = ndi.binary_closing(m, disk(S//2))
    m = fill_small_holes(m, 3*S*S)
    return remove_small(m, AMIN*S*S)
cream, red = clean(cream), clean(red)
elems = cream | red | grey

# ombra reale
# ombra MISURATA: quanto il fondo è più scuro del normale, pixel per pixel (niente modelli)
_bg = np.load(f'{base}/ritagli/ombra_1x.npz')['bg'][Y0:Y1, X0:X1]
_L1 = ndi.median_filter(np.asarray(src).astype(float).mean(2), 3)
dark1 = np.clip(1 - _L1/(_bg + 1e-6), 0, 1)
e1 = np.asarray(Image.fromarray(elems.astype(np.uint8)*255).resize((X1-X0, Y1-Y0), Image.BOX)) / 255.0
dark1[e1 > 0.3] = dark1.max()          # sotto il disegno: continuo, poi coperto
dark1 = ndi.gaussian_filter(dark1, 1.0)
dist1 = ndi.distance_transform_edt(e1 < 0.3)
dark1[(dist1 > RAGGIO) | ~own1[Y0:Y1, X0:X1]] = 0
if nome in ('cuore',):   # vicino ad altri disegni lo scuro è la loro ombra, non la nostra
    altri = np.zeros(raw['logo'].shape, bool)
    for k_ in names:
        if k_ != key: altri |= raw[k_]
    lm = np.load(f'{base}/ritagli/logo_maschere_4x.npz'); lx, ly, ls = lm['meta']
    lg = lm['letters'] | lm['under'] | lm['illu']
    lg1 = np.asarray(Image.fromarray(lg.astype(np.uint8)*255).resize((lg.shape[1]//ls, lg.shape[0]//ls), Image.BOX)) > 60
    altri[ly:ly+lg1.shape[0], lx:lx+lg1.shape[1]] |= lg1   # sagoma completa del logo (labbro scuro incluso)
    d_altri = ndi.distance_transform_edt(~altri)[Y0:Y1, X0:X1]
    dark1[d_altri < 24] = 0
dark = np.asarray(Image.fromarray(dark1.astype(np.float32)).resize((W, H), Image.BICUBIC))
vuoti = np.zeros_like(elems)
P = lambda m, sg_, e=0.45: trace(smooth_mask(m, sg_), eps=e)
LIV = ((0.12, 0.15), (0.20, 0.24), (0.30, 0.34), (0.42, 0.50))   # (soglia, scurimento reale della fascia)
layers = []; prev = 0.0
for t, cum in LIV:
    alpha = 1 - (1 - cum)/(1 - prev); prev = cum
    m = dark > t
    m = remove_small(ndi.binary_opening(m, disk(S//2)), 6*S*S)
    lab_, _ = ndi.label(m | elems); keep = np.unique(lab_[elems]); m = np.isin(lab_, keep[keep > 0]) & m
    m = fill_small_holes(m, 4*S*S)
    if PIENA and t < 0.2: continue
    if m.any() and not SENZA_OMBRA: layers.append((1.0 if PIENA else alpha, P(m | elems, 0.8*S, 0.5)))
rat = 1 - dark; k = 1.0
d_cream = P(cream, 0.6*S) if cream.any() else ''
d_red = P(red, 0.6*S) if red.any() else ''
allm = elems | ((dark > 0.12) & (not SENZA_OMBRA))
if nome == 'cuore':
    _b = np.load(f'{base}/ritagli/cuore_dettagli.npz')['bright']
    allm = allm | (np.asarray(Image.fromarray(_b[Y0:Y1, X0:X1].astype(np.uint8)*255).resize((W, H), Image.NEAREST)) > 0)
yy, xx = np.nonzero(allm); pad = 2*S
vx, vy = xx.min()-pad, yy.min()-pad; vw, vh = xx.max()+pad-vx, yy.max()+pad-vy
svg = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vx} {vy} {vw} {vh}" width="{vw/S*2:.0f}" height="{vh/S*2:.0f}">',
       f'<title>Mordimi - {nome}</title>',
       '<g id="ombra" fill="#000000" fill-rule="evenodd">' + ''.join(f'<path fill-opacity="{a:g}" d="{p}"/>' for a, p in layers) + '</g>']
if d_red: svg.append(f'<path id="rosso" fill="#8d2338" fill-rule="evenodd" d="{d_red}"/>')
d_grey = P(grey, 0.4*S) if grey.any() else ''
if d_grey: svg.append(f'<path id="grigio" fill="#d9d4d1" fill-rule="evenodd" d="{d_grey}"/>')
if d_cream: svg.append(f'<path id="crema" fill="#f4e6d7" fill-rule="evenodd" d="{d_cream}"/>')
# dettagli di vernice misurati sull'originale (solo cuore): macchie scure sul tratto + schizzi chiari
if nome == 'cuore':
    det = np.load(f'{base}/ritagli/cuore_dettagli.npz')
    a1 = np.asarray(Image.open(f'{base}/originale.jpg').convert('RGB').crop((0, 0, 595, 428))).astype(float)
    L1 = a1.mean(2)
    bg1 = np.load(f'{base}/ritagli/ombra_1x.npz')['bg']
    for nm_, dark_ in (('spots', True), ('bright', False)):
        labd, nd = ndi.label(det[nm_], np.ones((3, 3)))
        for i in range(1, nd+1):
            c1 = labd == i
            zona = ndi.binary_dilation(c1, iterations=2)
            if dark_:   # macchia scura: quanto è più scura della crema intorno (0..1)
                ref = np.median(L1[zona & det['stroke'] & ~c1]); pk = L1[c1].min()
                w = np.clip((ref - L1)/(ref - pk + 1e-6), 0, 1)
                col = a1[c1][np.argmin(L1[c1])]
            else:       # schizzo chiaro: quanto è più chiaro del fondo (0..1)
                ref = bg1[c1].mean(); pk = L1[c1].max()
                w = np.clip((L1 - ref)/(pk - ref + 1e-6), 0, 1)
                col = a1[c1][np.argmax(L1[c1])]
            w = np.where(zona, w, 0)
            wu = np.asarray(Image.fromarray(w[Y0:Y1, X0:X1].astype(np.float32)).resize((W, H), Image.BICUBIC))
            d_ = trace(ndi.gaussian_filter(wu, 0.25*S), level=0.5, eps=0.3, min_len=4)
            colh = '#%02x%02x%02x' % tuple(col.astype(int))
            if d_: svg.append(f'<path class="vernice" fill="{colh}" d="{d_}"/>')
svg.append('</svg>')
open(out, 'w').write('\n'.join(svg)); print('ok', out)
