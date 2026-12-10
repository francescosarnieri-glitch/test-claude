# Logo -> SVG: lettere/striscia/illustrazione tracciate; contorno = stroke vero; ombra = copia spostata.
import numpy as np, sys
from scipy import ndimage as ndi
sys.path.insert(0, sys.argv[1] + '/script')
from vettore import *
base = sys.argv[1]; out = sys.argv[2]
d = np.load(f'{base}/ritagli/logo_maschere_4x.npz')
up = d['up'].astype(float); X0, Y0, S = d['meta']
letters, under, illu = d['letters'], d['under'], d['illu']

OUT_W = 2.4*S      # spessore contorno nero (verso l'esterno), in unità 4x
SH = (2.2*S, 2.8*S)  # spostamento ombra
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

H, W = letters.shape
allm = letters | under | illu
ys, xs = np.nonzero(allm)
pad = OUT_W + 6
vx, vy = xs.min() - pad, ys.min() - pad
vw = xs.max() + pad + SH[0] - vx; vh = ys.max() + pad + SH[1] - vy
stroke = f'stroke="{NERO}" stroke-width="{2*OUT_W:.1f}" stroke-linejoin="round"'
svg = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vx:.1f} {vy:.1f} {vw:.1f} {vh:.1f}" '
       f'width="{vw/S*2:.0f}" height="{vh/S*2:.0f}">',
       '<title>Mordimi - logo</title>',
       f'<g id="ombra" transform="translate({SH[0]:.1f},{SH[1]:.1f})">'
       f'<path d="{d_letters}" fill="{OMBRA}" fill-rule="evenodd" stroke="{OMBRA}" stroke-width="{2*OUT_W:.1f}" stroke-linejoin="round"/></g>',
       f'<g id="contorno" fill="{NERO}" fill-rule="evenodd" {stroke}>'
       f'<path d="{d_illu}"/><path d="{d_under}"/></g>',
       '<g id="bocca-pizza" fill-rule="evenodd">'] + \
      [f'<path fill="{c}" d="{p}"/>' for c, p in layers] + \
      ['</g>',
       f'<path id="striscia" fill="#8d2338" fill-rule="evenodd" d="{d_under}"/>',
       f'<path id="contorno-scritta" fill="{NERO}" fill-rule="evenodd" {stroke} d="{d_letters}"/>',
       f'<path id="scritta" fill="#f4e6d7" fill-rule="evenodd" d="{d_letters}"/>',
       '</svg>']
open(out, 'w').write('\n'.join(svg))
print('ok', len(open(out).read())//1024, 'KB')
