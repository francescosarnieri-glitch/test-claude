# Logo -> SVG: lettere/striscia/illustrazione tracciate; contorno = stroke vero; ombra = ricavata dall'originale (3 livelli).
import numpy as np, sys
from scipy import ndimage as ndi
sys.path.insert(0, sys.argv[1] + '/script')
from vettore import *
base = sys.argv[1]; out = sys.argv[2]
PIENA = len(sys.argv) > 3 and sys.argv[3] == 'piena'   # ombra tutta nera piena
d = np.load(f'{base}/ritagli/logo_maschere_4x.npz')
up = d['up'].astype(float); X0, Y0, S = d['meta']
letters, under, illu = d['letters'], d['under'], d['illu']

OUT_W = 2.4*S      # spessore contorno nero (verso l'esterno), in unità 4x
NERO, OMBRA = '#000000', '#1e1e1e'

# --- classi colore dell'illustrazione: (colore osservato, colore finale), dal basso verso l'alto
classes = [
    ((18, 9, 10),    '#160b0d'),  # linee scure interne
    ((40, 6, 10),    '#3d0a14'),  # bordeaux scurissimo (punta labbro)
    ((78, 13, 22),   '#5f1426'),  # bordeaux scuro (ombre labbra)
    ((129, 21, 38),  '#8d2338'),  # Borgogna
    ((179, 97, 40),  '#b5652c'),  # crosta / ombra formaggio
    ((205, 125, 60), '#dc9142'),  # formaggio medio
    ((240, 165, 75), '#f2ab55'),  # formaggio chiaro
    ((195, 163, 154),'#c7a69e'),  # ombra denti grigio-rosata
    ((242, 224, 214),'#f4e6d7'),  # Crema (denti, riflessi)
]
obs = np.array([c[0] for c in classes], float)
dist = ((up[..., None, :] - obs[None, None])**2).sum(-1)
lab = np.argmin(dist, -1)
votes = np.stack([ndi.gaussian_filter((lab == k).astype(float), 3.5) for k in range(len(classes))], -1)
lab = np.argmax(votes, -1)
lab[~illu] = -1

def P(m, sigma=0.9*S, eps=0.45):
    return trace(smooth_mask(m, sigma), eps=eps)

d_letters = P(letters, 1.1*S)
d_under = P(under, 1.2*S)
d_illu = P(illu, 0.7*S)

layers = []
for k, (_, col) in enumerate(classes):
    m = illu if k == 0 else (lab >= k)
    m = fill_small_holes(remove_small(m, 10*S*S), 6*S*S)
    path = P(m, 0.6*S, 0.4)
    if path: layers.append((col, path))

# ---- PENNELLATA VERA: i pixel originali delle lettere (ingranditi 4x), ritagliati dal contorno vettoriale.
#   Il bordo dell'immagine viene esteso con il colore interno più vicino, così il nero del fondo non entra.
import base64, io as _io
from PIL import Image as _Im, ImageFilter as _IF
_orig = _Im.open(f'{base}/originale.jpg').convert('RGB')
_h, _w = letters.shape
_crop = _orig.crop((X0, Y0, X0 + _w//S, Y0 + _h//S)).resize((_w, _h), _Im.LANCZOS)
_crop = _crop.filter(_IF.UnsharpMask(radius=2, percent=60, threshold=2))
_px = np.asarray(_crop).copy()
inner_l = ndi.binary_erosion(letters, disk(int(0.6*S)))
_, (_iy, _ix) = ndi.distance_transform_edt(~inner_l, return_indices=True)
_px = _px[_iy, _ix]
BASE = '#%02x%02x%02x' % tuple(np.median(_px[inner_l], 0).astype(int))
_ys, _xs = np.nonzero(ndi.binary_dilation(letters, disk(2*S)))
TEX_BOX = (_xs.min(), _ys.min(), _xs.max()+1, _ys.max()+1)
_buf = _io.BytesIO(); _Im.fromarray(_px[TEX_BOX[1]:TEX_BOX[3], TEX_BOX[0]:TEX_BOX[2]]).save(_buf, 'JPEG', quality=93)
TEX_B64 = base64.b64encode(_buf.getvalue()).decode()
print('base lettere', BASE, ' pennellata originale', TEX_BOX, len(TEX_B64)//1024, 'KB')
# ---- LABBRA VERE: i pixel originali delle labbra (rossi, ombre, riflessi) dentro il loro contorno vettoriale
_red = (lab >= 1) & (lab <= 3)
_lr, _nr = ndi.label(ndi.binary_closing(_red, disk(S)))
_sz = ndi.sum(np.ones_like(_lr), _lr, range(1, _nr+1))
labbra = np.isin(_lr, 1 + np.nonzero(_sz > 0.25*_sz.max())[0])  # solo le labbra: i pezzi rossi grandi (non i salami)
labbra = fill_small_holes(labbra, 400*S*S) & illu               # dentro anche i riflessi chiari
d_labbra = P(labbra, 0.6*S, 0.4)
_in = ndi.binary_erosion(labbra, disk(S))
_, (_iy2, _ix2) = ndi.distance_transform_edt(~_in, return_indices=True)
_lp = np.asarray(_crop)[_iy2, _ix2]
_ys, _xs = np.nonzero(ndi.binary_dilation(labbra, disk(2*S)))
LAB_BOX = (_xs.min(), _ys.min(), _xs.max()+1, _ys.max()+1)
_buf = _io.BytesIO(); _Im.fromarray(_lp[LAB_BOX[1]:LAB_BOX[3], LAB_BOX[0]:LAB_BOX[2]]).save(_buf, 'JPEG', quality=93)
LAB_B64 = base64.b64encode(_buf.getvalue()).decode()
print('labbra originali', LAB_BOX, len(LAB_B64)//1024, 'KB')
H, W = letters.shape
# ---- OMBRA REALE dall'originale (rapporto luminosità / fondo locale)
from PIL import Image
o = np.load(f'{base}/ritagli/ombra_1x.npz')['ratio']
raw = np.load(f'{base}/ritagli/maschere_grezze.npz')
names = ['logo', 'corona', 'cuore', 'tagline', 'slogan', 'cuoricino']
code = np.zeros(o.shape, np.int8) - 1
for i, k in enumerate(names): code[raw[k]] = i
_, (iy, ix) = ndi.distance_transform_edt(code < 0, return_indices=True)
nearest = code[iy, ix]
h1, w1 = H//S, W//S
rat = np.asarray(Image.fromarray(o[Y0:Y0+h1, X0:X0+w1].astype(np.float32)).resize((W, H), Image.BICUBIC))
own = np.asarray(Image.fromarray((nearest[Y0:Y0+h1, X0:X0+w1] == 0).astype(np.uint8)*255).resize((W, H), Image.BILINEAR)) > 127
elems = letters | under | illu
vuoti = (ndi.binary_fill_holes(letters) & ~letters) | (ndi.binary_fill_holes(illu) & ~illu)
near = ndi.binary_dilation(elems, disk(4*S))
shadow_layers = []
for t, alpha in ((0.75, 0.45), (0.62, 0.45), (0.50, 1.0)):
    m = (rat < t) & own & ~vuoti
    m = ndi.binary_opening(m, disk(S))
    lab_, n_ = ndi.label(m)
    keep = np.unique(lab_[near]); m = np.isin(lab_, keep[keep > 0])
    m = fill_small_holes(remove_small(m, 80*S*S), 80*S*S) & ~vuoti
    shadow_layers.append((1.0 if PIENA else alpha, P(m | elems, 2.5*S, 0.6)))
allm_sh = (rat < 0.75) & own
allm = letters | under | illu | (shadow_any := allm_sh & ndi.binary_dilation(letters|under|illu, disk(25*S)))
ys, xs = np.nonzero(allm)
pad = OUT_W + 6
vx, vy = xs.min() - pad, ys.min() - pad
vw = xs.max() + pad - vx; vh = ys.max() + pad - vy
stroke = f'stroke="{NERO}" stroke-width="{2*OUT_W:.1f}" stroke-linejoin="round"'
svg = [f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="{vx:.1f} {vy:.1f} {vw:.1f} {vh:.1f}" '
       f'width="{vw/S*2:.0f}" height="{vh/S*2:.0f}">',
       '<title>Mordimi - logo</title>',
       '<g id="ombra" fill="#000000" fill-rule="evenodd">' + ''.join(f'<path fill-opacity="{a:g}" d="{p}"/>' for a, p in shadow_layers) + '</g>',
       f'<g id="contorno" fill="{NERO}" fill-rule="evenodd" {stroke}>'
       f'<path d="{d_illu}"/><path d="{d_under}"/></g>',
       '<g id="bocca-pizza" fill-rule="evenodd">'] + \
      [f'<path fill="{c}" d="{p}"/>' for c, p in layers] + \
      ['</g>',
       f'<clipPath id="taglio-labbra"><path clip-rule="evenodd" d="{d_labbra}"/></clipPath>',
       f'<image id="labbra" clip-path="url(#taglio-labbra)" x="{LAB_BOX[0]}" y="{LAB_BOX[1]}" width="{LAB_BOX[2]-LAB_BOX[0]}" height="{LAB_BOX[3]-LAB_BOX[1]}" preserveAspectRatio="none" xlink:href="data:image/jpeg;base64,{LAB_B64}"/>',
       f'<path id="striscia" fill="#8d2338" fill-rule="evenodd" d="{d_under}"/>',
       f'<path id="contorno-scritta" fill="{NERO}" fill-rule="evenodd" {stroke} d="{d_letters}"/>',
       f'<path id="scritta" fill="{BASE}" fill-rule="evenodd" d="{d_letters}"/>',
       f'<clipPath id="taglio-scritta"><path clip-rule="evenodd" d="{d_letters}"/></clipPath>',
       f'<image id="pennellata" clip-path="url(#taglio-scritta)" x="{TEX_BOX[0]}" y="{TEX_BOX[1]}" width="{TEX_BOX[2]-TEX_BOX[0]}" height="{TEX_BOX[3]-TEX_BOX[1]}" preserveAspectRatio="none" xlink:href="data:image/jpeg;base64,{TEX_B64}"/>',
       '</svg>']
open(out, 'w').write('\n'.join(svg))
print('ok', len(open(out).read())//1024, 'KB')
