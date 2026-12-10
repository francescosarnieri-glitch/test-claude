# Ombra reale: zone del fondo nettamente più scure del fondo locale, attaccate ai disegni.
import numpy as np, sys
from PIL import Image
from scipy import ndimage as ndi
base = sys.argv[1]
a = np.asarray(Image.open(f'{base}/originale.jpg').convert('RGB').crop((0, 0, 595, 428))).astype(float)
L = ndi.median_filter(a.mean(2), 3)
raw = np.load(f'{base}/ritagli/maschere_grezze.npz')
pieces = ['logo', 'corona', 'cuore', 'tagline', 'slogan', 'cuoricino']
elem = np.zeros(L.shape, bool)
for k in pieces: elem |= raw[k]
# fondo locale (media pesata solo sui pixel di fondo "normali")
w = (~ndi.binary_dilation(elem, iterations=4)).astype(float)
for _ in range(3):
    bg = ndi.gaussian_filter(L*w, 20) / (ndi.gaussian_filter(w, 20) + 1e-6)
    w = (~ndi.binary_dilation(elem, iterations=4) & (L > 0.75*bg)).astype(float)
ratio = ndi.gaussian_filter(L, 2.0) / (bg + 1e-6)
np.savez_compressed(f'{base}/ritagli/ombra_1x.npz', ratio=ratio, bg=bg)
v = np.clip(ratio, 0, 1.2)/1.2*255
Image.fromarray(v.astype(np.uint8)).resize((1190, 856)).save(sys.argv[2])
