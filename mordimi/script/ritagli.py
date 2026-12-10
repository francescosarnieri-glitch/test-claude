# Ritaglia i 5 pezzi dal riquadro (0,0,595,428) dell'originale.
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
import sys
base = sys.argv[1]
im = Image.open(f'{base}/originale.jpg').convert('RGB').crop((0,0,595,428))
a = np.asarray(im).astype(int); R,G,B = a[...,0],a[...,1],a[...,2]
L = (R+G+B)/3
fg = (L>140) | ((R-np.maximum(G,B))>25) & (R>70) | ((R>150)&(G>90)&(B<110))
fg = ndi.binary_opening(fg, iterations=1)
lab, n = ndi.label(ndi.binary_dilation(fg, iterations=1))
# zone di assegnazione (centroide del componente)
def piece(cy, cx, y0, y1, x0, x1):
    if y1 < 112 and x1 < 235 and x0 > 100: return 'corona'
    if x0 > 470 and y1 < 125: return 'cuore'
    if cy > 345 and x0 > 520: return 'cuoricino'
    if cy > 345: return 'slogan'
    if y0 >= 304 and y1 < 345 and x0 > 140: return 'tagline'
    if cy < 318: return 'logo'
    return 'altro'
masks = {}
for i, sl in enumerate(ndi.find_objects(lab), 1):
    comp = (lab[sl] == i) & fg[sl]
    if comp.sum() < 4: continue
    ys, xs = np.nonzero(lab == i)
    p = piece(ys.mean(), xs.mean(), ys.min(), ys.max(), xs.min(), xs.max())
    m = masks.setdefault(p, np.zeros(fg.shape, bool)); m |= (lab == i)
for p, m in masks.items():
    ys, xs = np.nonzero(m); print(p, xs.min(), ys.min(), xs.max(), ys.max())
np.savez_compressed(f'{base}/ritagli/maschere_grezze.npz', **masks)
names = {'logo':'1_logo','corona':'2_corona','cuore':'3_cuore','tagline':'4_pizza_street_food_amore','slogan':'5_non_guardarla_mordila'}
tiles = []
for p, fn in names.items():
    m = masks[p]; ys, xs = np.nonzero(m)
    pad = 6
    box = (max(xs.min()-pad,0), max(ys.min()-pad,0), min(xs.max()+pad+1,595), min(ys.max()+pad+1,428))
    other = np.zeros_like(m)
    for q, mq in masks.items():
        if q != p: other |= ndi.binary_dilation(mq, iterations=3)
    other &= ~ndi.binary_dilation(m, iterations=2)
    b = a.copy(); b[other] = (40,40,40)  # copre i pezzi vicini con grigio fondo
    crop = Image.fromarray(b.astype(np.uint8)).crop(box)
    crop.save(f'{base}/ritagli/{fn}.png'); tiles.append((fn, crop))
# tavola di anteprima
W = 1400; y = 10; sheet = Image.new('RGB', (W, 3000), (235,235,235)); d = ImageDraw.Draw(sheet)
for fn, c in tiles:
    s = min(3, (W-20)/c.width); c2 = c.resize((int(c.width*s), int(c.height*s)), Image.LANCZOS)
    d.text((10,y), fn, fill=(0,0,0)); y += 14
    sheet.paste(c2, (10,y)); y += c2.height + 16
sheet.crop((0,0,W,y)).save(f'{base}/ritagli/anteprima_ritagli.png')
