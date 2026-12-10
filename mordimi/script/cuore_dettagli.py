# Cuore: macchie scure sul tratto e schizzi/colature chiare intorno, misurati sull'originale (1x).
import numpy as np, sys
from PIL import Image
from scipy import ndimage as ndi
base = sys.argv[1]
sys.path.insert(0, base + '/script')
from vettore import fill_small_holes
a = np.asarray(Image.open(f'{base}/originale.jpg').convert('RGB').crop((0, 0, 595, 428))).astype(float)
L = a.mean(2); bg = np.load(f'{base}/ritagli/ombra_1x.npz')['bg']
raw = np.load(f'{base}/ritagli/maschere_grezze.npz')
near = ndi.binary_dilation(raw['cuore'], iterations=2)
stroke = fill_small_holes((L > 120) & near, 25)          # tratto, senza riempire l'interno del cuore
core = ndi.binary_erosion(stroke, iterations=1)
vals = np.where(stroke, L, np.nan)
pad = np.pad(vals, 4, constant_values=np.nan)
win = np.lib.stride_tricks.sliding_window_view(pad, (9, 9))
loc = np.nanmedian(win, axis=(-1, -2))                    # crema "pulita" intorno a ogni punto
spots = core & (L < loc - 22)
spots = ndi.binary_opening(spots, np.ones((1, 1))) 
# schizzi chiari fuori dal tratto
lm = np.load(f'{base}/ritagli/logo_maschere_4x.npz'); lx, ly, ls = lm['meta']; lg = lm['letters'] | lm['under'] | lm['illu']
lg1 = np.asarray(Image.fromarray(lg.astype(np.uint8)*255).resize((lg.shape[1]//ls, lg.shape[0]//ls), Image.BOX)) > 60
logo = np.zeros(L.shape, bool); logo[ly:ly+lg1.shape[0], lx:lx+lg1.shape[1]] = lg1
d = ndi.distance_transform_edt(~stroke)
cand = (L > np.maximum(2.2*bg, 85)) & ~ndi.binary_dilation(stroke, iterations=1) & (d < 45) & ~ndi.binary_dilation(logo, iterations=2)
lab, n = ndi.label(cand, np.ones((3, 3)))
bright = np.zeros_like(cand)
for i in range(1, n+1):
    c = lab == i
    if L[c].max() >= 110: bright |= c                     # sotto 110 sono graffi del fondo, non vernice
out = {'spots': spots, 'bright': bright, 'stroke': stroke}
np.savez_compressed(f'{base}/ritagli/cuore_dettagli.npz', **out)
for nm, m in (('macchie scure', spots), ('schizzi chiari', bright)):
    lab, n = ndi.label(m, np.ones((3, 3))); print(nm, n)
    for i in range(1, n+1):
        ys, xs = np.nonzero(lab == i); c = lab == i
        print(f'   ({int(xs.mean())},{int(ys.mean())}) {c.sum()}px  medio {a[c].mean(0).astype(int)}  max L {int(L[c].max())}')
X0, Y0, X1, Y1 = 462, 20, 572, 150
o = a[Y0:Y1, X0:X1].astype(np.uint8)
v = o.copy(); v[spots[Y0:Y1, X0:X1]] = (255, 0, 255); v[bright[Y0:Y1, X0:X1]] = (0, 255, 255)
s = Image.new('RGB', (1780, 1040)); s.paste(Image.fromarray(o).resize((880, 1040), Image.LANCZOS), (0, 0))
s.paste(Image.fromarray(v).resize((880, 1040), Image.NEAREST), (900, 0)); s.save(sys.argv[2])
