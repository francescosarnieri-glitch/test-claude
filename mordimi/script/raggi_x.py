# "Radiografia": il pezzo ha un'ombra sua? Scurimento del fondo per distanza e direzione.
import numpy as np, sys
from PIL import Image
from scipy import ndimage as ndi
base, key, out = sys.argv[1:4]
a = np.asarray(Image.open(f'{base}/originale.jpg').convert('RGB').crop((0, 0, 595, 428))).astype(float)
bg = np.load(f'{base}/ritagli/ombra_1x.npz')['bg']
L = ndi.median_filter(a.mean(2), 3); dark = np.clip(1 - L/bg, 0, 1)
R, G, B = a[..., 0], a[..., 1], a[..., 2]
raw = np.load(f'{base}/ritagli/maschere_grezze.npz')
_ys, _xs = np.nonzero(raw[key])
zona = np.zeros(L.shape, bool); zona[_ys.min()-2:_ys.max()+3, _xs.min()-2:_xs.max()+3] = True
zona &= ~ndi.binary_dilation(np.logical_or.reduce([raw[k] for k in ('logo', 'tagline', 'slogan') if k != key]), iterations=1)
el = zona & ((L > 95) | ((R - G > 35) & (R > 90)))
el = ndi.binary_dilation(el, iterations=1)
lm = np.load(f'{base}/ritagli/logo_maschere_4x.npz'); lx, ly, ls = lm['meta']; lg = lm['letters'] | lm['under'] | lm['illu']
lg1 = np.asarray(Image.fromarray(lg.astype(np.uint8)*255).resize((lg.shape[1]//ls, lg.shape[0]//ls), Image.BOX)) > 60
altri = np.zeros(L.shape, bool); altri[ly:ly+lg1.shape[0], lx:lx+lg1.shape[1]] = lg1
for k in raw.files:
    if k not in (key, 'logo'): altri |= raw[k]
d = ndi.distance_transform_edt(~el); da = ndi.distance_transform_edt(~altri)
free = ~el & (da > 24) & (L < 110)
print(f'Pezzo: {key}')
for lo, hi in ((0, 2), (2, 4), (4, 7), (7, 12), (15, 30)):
    z = free & (d >= lo) & (d < hi)
    print(f'  {lo:>2}-{hi:<2}px: {dark[z].mean()*100:5.1f}%  ({z.sum()} px)' if z.any() else f'  {lo}-{hi}px: -')
_, (iy, ix) = ndi.distance_transform_edt(~el, return_indices=True)
yy, xx = np.mgrid[0:L.shape[0], 0:L.shape[1]]
ring = free & (d >= 1) & (d < 6)
s_ = (xx - ix) + (yy - iy)
print(f'  basso-destra {dark[ring & (s_ > 0)].mean()*100:.1f}%   alto-sinistra {dark[ring & (s_ < 0)].mean()*100:.1f}%')
z = free & (d >= 15) & (d < 30); print(f'  grana normale del fondo: ±{dark[z].std()*100:.1f}%')
ys, xs = np.nonzero(raw[key]); X0, Y0, X1, Y1 = max(xs.min()-25, 0), max(ys.min()-25, 0), min(xs.max()+26, 595), min(ys.max()+26, 428)
c = dark[Y0:Y1, X0:X1]
v = np.clip(ndi.gaussian_filter(c, 0.8)/0.45, 0, 1)*255
rgb = np.stack([v, v*0.6, v*0.2], -1); rgb[el[Y0:Y1, X0:X1]] = (60, 120, 255)
rgb[(da[Y0:Y1, X0:X1] <= 24)] *= 0.35; rgb[altri[Y0:Y1, X0:X1]] = (150, 0, 40)
Z = 4
o = Image.fromarray(a[Y0:Y1, X0:X1].astype(np.uint8)).resize(((X1-X0)*Z, (Y1-Y0)*Z), Image.LANCZOS)
x = Image.fromarray(rgb.astype(np.uint8)).resize(((X1-X0)*Z, (Y1-Y0)*Z), Image.NEAREST)
s = Image.new('RGB', (o.width, o.height*2 + 10), (255, 255, 255)); s.paste(o, (0, 0)); s.paste(x, (0, o.height + 10)); s.save(out)
