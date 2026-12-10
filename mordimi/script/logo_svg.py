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

# ---- PENNELLATA dentro le lettere, misurata sull'originale:
#   base = colore medio reale; velature = zone più calde (variazione lenta); venature = tratti fini più scuri del loro intorno
inner_l = ndi.binary_erosion(letters, disk(int(0.6*S)))
Lu = up.mean(2); warmth = up[..., 0] - up[..., 2]
BASE = '#%02x%02x%02x' % tuple(np.median(up[inner_l], 0).astype(int))
def col(m):
    return '#%02x%02x%02x' % tuple(np.median(up[m], 0).astype(int))
tex_layers = []
wl = ndi.gaussian_filter(np.where(inner_l, warmth, np.median(warmth[inner_l])), 2.0*S)
vel = inner_l & (wl > np.percentile(wl[inner_l], 72))
vel = remove_small(vel, 6*S*S)
if vel.any(): tex_layers.append((col(vel), trace(smooth_mask(vel, 0.8*S), eps=0.5)))
def _hp(x): return ndi.gaussian_filter(x, 0.35*S) - ndi.gaussian_filter(x, 2.5*S)
sc = -_hp(Lu) + 0.8*_hp(warmth)   # venature: più scure E più calde del loro intorno (grana del pennello)
for thr, minarea in ((3, 0.5), (8, 0.4), (20, 0.3)):
    m = inner_l & (sc > thr)
    m = remove_small(m, int(minarea*S*S))
    if m.any(): tex_layers.append((col(m), trace(smooth_mask(m, 0.25*S), eps=0.3, min_len=4)))
print('base lettere', BASE, ' strati pennellata', [c for c, _ in tex_layers])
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
svg = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vx:.1f} {vy:.1f} {vw:.1f} {vh:.1f}" '
       f'width="{vw/S*2:.0f}" height="{vh/S*2:.0f}">',
       '<title>Mordimi - logo</title>',
       '<g id="ombra" fill="#000000" fill-rule="evenodd">' + ''.join(f'<path fill-opacity="{a:g}" d="{p}"/>' for a, p in shadow_layers) + '</g>',
       f'<g id="contorno" fill="{NERO}" fill-rule="evenodd" {stroke}>'
       f'<path d="{d_illu}"/><path d="{d_under}"/></g>',
       '<g id="bocca-pizza" fill-rule="evenodd">'] + \
      [f'<path fill="{c}" d="{p}"/>' for c, p in layers] + \
      ['</g>',
       f'<path id="striscia" fill="#8d2338" fill-rule="evenodd" d="{d_under}"/>',
       f'<path id="contorno-scritta" fill="{NERO}" fill-rule="evenodd" {stroke} d="{d_letters}"/>',
       f'<path id="scritta" fill="{BASE}" fill-rule="evenodd" d="{d_letters}"/>',
       '<g id="pennellata" fill-rule="evenodd">' + ''.join(f'<path fill="{c}" d="{p}"/>' for c, p in tex_layers) + '</g>',
       '</svg>']
open(out, 'w').write('\n'.join(svg))
print('ok', len(open(out).read())//1024, 'KB')
