# "PIZZA • STREET FOOD • AMORE": lettere Montserrat posizionate (tagline_fit.json) + pallini misurati.
import numpy as np, sys, json, re
from PIL import Image
from scipy import ndimage as ndi
base, out = sys.argv[1:3]
j = json.load(open(f'{base}/ritagli/tagline_fit.json')); S, X0, Y0 = j['S'], j['X0'], j['Y0']
a = np.asarray(Image.open(f'{base}/originale.jpg').convert('RGB').crop((0, 0, 595, 428))).astype(float)
# pallini: centro e raggio dal "peso" del rosso, colore nel punto più pieno
dots = []
for cx, cy in ((231, 331), (408, 321)):
    win = a[cy-6:cy+7, cx-6:cx+7]; R, G = win[..., 0], win[..., 1]
    w = np.clip((R - G - 20)/100, 0, 1)
    yy, xx = np.mgrid[cy-6:cy+7, cx-6:cx+7]
    mx, my = (w*xx).sum()/w.sum() + 0.5, (w*yy).sum()/w.sum() + 0.5
    r = np.sqrt(w.sum()/np.pi)
    col = win[np.unravel_index(np.argmax(w), w.shape)].astype(int)
    dots.append(((mx - X0)*S, (my - Y0)*S, r*S, '#%02x%02x%02x' % tuple(col)))
    print(f'pallino ({mx:.1f},{my:.1f}) diametro {2*r:.1f}px colore #%02x%02x%02x' % tuple(col))
# colore lettere: crema chiara misurata al centro delle aste
L = a.mean(2); m = (L > 200) & ndi.binary_dilation(np.load(f'{base}/ritagli/maschere_grezze.npz')['tagline'], iterations=1)
lc = np.median(a[m], axis=0).astype(int); LET = '#%02x%02x%02x' % tuple(lc); print('colore lettere', LET)
d = j['d']
nums = np.array(list(map(float, re.findall(r'-?\d+\.?\d*', d)))).reshape(-1, 2)
xs = np.r_[nums[:, 0], [x - r for x, y, r, c in dots], [x + r for x, y, r, c in dots]]
ys = np.r_[nums[:, 1], [y - r for x, y, r, c in dots], [y + r for x, y, r, c in dots]]
pad = 1*S
vx, vy, vw, vh = xs.min()-pad, ys.min()-pad, xs.max()-xs.min()+2*pad, ys.max()-ys.min()+2*pad
svg = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vx:.1f} {vy:.1f} {vw:.1f} {vh:.1f}" width="{vw/S*2:.0f}" height="{vh/S*2:.0f}">',
       '<title>Mordimi - PIZZA STREET FOOD AMORE</title>',
       f'<path id="lettere" fill="{LET}" d="{d}"/>'] + \
      [f'<circle class="pallino" cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="{c}"/>' for x, y, r, c in dots] + ['</svg>']
open(out, 'w').write('\n'.join(svg)); print('ok', out)
