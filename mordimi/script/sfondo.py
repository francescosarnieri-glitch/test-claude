# Sfondo da stampare sul forex: il fondo dell'originale SENZA pezzi, ombre, firma e cuoricino.
# Le zone tolte vengono ricostruite con la grana vera dell'originale (pezzi di fondo presi da zone pulite).
import sys, numpy as np, cv2
from PIL import Image
from scipy import ndimage as ndi
base = sys.argv[1]; SC = int(sys.argv[2]) if len(sys.argv) > 2 else 4
a = np.asarray(Image.open(f'{base}/originale.jpg').convert('RGB'))[:428, :595].astype(np.float32)
raw = np.load(f'{base}/ritagli/maschere_grezze.npz')
fg = np.zeros(a.shape[:2], bool)
for k in raw.files: fg |= raw[k]
rat = np.load(f'{base}/ritagli/ombra_1x.npz')['ratio']
L = a.mean(2)
# tutto ciò che non è fondo: pezzi + ombre scure attorno + qualunque chiaro/colorato vicino (firma, cuoricino)
near = ndi.distance_transform_edt(~fg) < 30
ombra = (rat < 0.9) & near
chiaro = (L > 95) | (np.abs(a[..., 0] - a[..., 2]) > 30)
togli = fg | ombra | (chiaro & (ndi.distance_transform_edt(~fg) < 12))
togli = ndi.binary_closing(togli, iterations=3)
togli = ndi.binary_dilation(togli, iterations=2)
# i buchi chiusi dentro le figure (dentro O, D, tra denti...) restano fondo originale: lì l'adesivo è trasparente
buchi = ndi.binary_fill_holes(fg) & ~ndi.binary_dilation(fg, iterations=2)
togli |= buchi    # anche dentro le lettere: fondo pulito (l'ombra la mette l'adesivo)
# isole di fondo piccole rimaste tra le figure: sono in ombra/sporche, si ricostruiscono anche quelle
_l, _n = ndi.label(~togli); _sz = ndi.sum(np.ones_like(_l), _l, range(1, _n+1))
togli |= np.isin(_l, 1 + np.nonzero(_sz < 3000)[0])
np.save(f'{base}/ritagli/sfondo_togli.npy', togli)
print('da ricostruire: %.1f%% del riquadro' % (100*togli.mean()))
Image.fromarray(np.where(togli[..., None], [0, 200, 0], a).astype(np.uint8)).save(f'{base}/anteprime/sfondo_zone_tolte.png')

# ---- ricostruzione: luce generale dal fondo LONTANO dalle figure + grana copiata da zone pulite
ok = ~togli
lontano = ok & (ndi.distance_transform_edt(~fg) > 25)
def norm_blur(x, m, sg):
    w = ndi.gaussian_filter(m.astype(np.float32), sg)
    return np.stack([ndi.gaussian_filter(np.where(m, x[..., c], 0), sg) for c in range(3)], -1) / np.maximum(w, 1e-4)[..., None]
low_ok = norm_blur(a, ok, 6)          # luce locale calcolata solo sul fondo pulito
grana = a - low_ok
luce = norm_blur(low_ok, lontano, 60)
# raccordo: vicino al bordo della zona tolta la luce passa gradualmente da quella reale a quella stimata
dd = ndi.distance_transform_edt(togli)
t = np.clip(dd/25, 0, 1)[..., None]
luce_fine = np.where(togli[..., None], norm_blur(a, ok, 10)*(1-t) + luce*t, low_ok)
H, W = ok.shape; P, O = 28, 8; st = P - O
rng = np.random.default_rng(7)
okI = ndi.binary_erosion(ok, iterations=2)
srcs = np.array([(y, x) for y in range(0, H-P, 2) for x in range(0, W-P, 2) if okI[y:y+P, x:x+P].all()])
print('pezzi di fondo pulito disponibili', len(srcs))
out = np.where(ok[..., None], grana, 0).astype(np.float32); filled = ok.copy()
ramp = np.minimum(np.minimum(np.arange(P)+1, P-np.arange(P))/O, 1)
for y in range(0, H, st):
    for x in range(0, W, st):
        y1, x1 = min(y+P, H), min(x+P, W); h, w = y1-y, x1-x
        need = togli[y:y1, x:x1]
        if not need.any(): continue
        known = filled[y:y1, x:x1]; tgt = out[y:y1, x:x1]
        cand = srcs[rng.choice(len(srcs), 200)]
        cs = np.array([(((grana[sy:sy+h, sx:sx+w] - tgt)**2).sum(-1) * known).sum() for sy, sx in cand])
        bc = cand[rng.choice(np.argsort(cs)[:15])]    # tra i 15 che si raccordano meglio, uno a caso (grana viva, non ripetuta)
        g = grana[bc[0]:bc[0]+h, bc[1]:bc[1]+w]
        fe = np.minimum.outer(ramp[:h], ramp[:w])
        wgt = np.where(known, fe, 1.0) * need          # sovrapposizione sfumata, pixel nuovi pieni, originale intatto
        out[y:y1, x:x1] = tgt*(1-wgt[..., None]) + g*wgt[..., None]
        filled[y:y1, x:x1] |= need
sf = np.clip(luce_fine + out, 0, 255)
sf = np.where(ok[..., None], a, sf)
Image.fromarray(sf.astype(np.uint8)).save(f'{base}/ritagli/sfondo_1x.png')

# ---- file di stampa: ingrandito (Lanczos + leggera nitidezza), JPG alta qualità + PDF
from PIL import ImageFilter
big = Image.fromarray(sf.astype(np.uint8)).resize((595*SC, 428*SC), Image.LANCZOS).filter(ImageFilter.UnsharpMask(radius=2, percent=50, threshold=2))
import os; os.makedirs(f'{base}/sfondo_forex', exist_ok=True)
big.save(f'{base}/sfondo_forex/sfondo_forex.jpg', quality=95, dpi=(150, 150))
big.save(f'{base}/sfondo_forex/sfondo_forex.pdf', resolution=150)
print('sfondo', big.size)
