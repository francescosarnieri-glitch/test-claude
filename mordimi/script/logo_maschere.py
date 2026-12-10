# Logo: separa lettere, striscia rossa e illustrazione (bocca+pizza) a 4x.
import numpy as np, sys
from PIL import Image
from scipy import ndimage as ndi
sys.path.insert(0, sys.argv[1] + '/script')
from vettore import *
base = sys.argv[1]; S = 4
X0, Y0, X1, Y1 = 25, 12, 581, 346            # zona logo nel riquadro (1x)
src = Image.open(f'{base}/originale.jpg').convert('RGB').crop((X0, Y0, X1, Y1))
W, H = src.width*S, src.height*S
up = np.asarray(src.resize((W, H), Image.BICUBIC)).astype(float)
up = ndi.median_filter(up, size=(5, 5, 1))
R, G, B = up[..., 0], up[..., 1], up[..., 2]
L = up.mean(2); chroma = up.max(2) - up.min(2)

raw = np.load(f'{base}/ritagli/maschere_grezze.npz')
def to4(m):
    m = m[Y0:Y1, X0:X1]
    return np.asarray(Image.fromarray(m.astype(np.uint8)*255).resize((W, H), Image.NEAREST)) > 0
roi = np.ones((H, W), bool)
other = np.zeros_like(roi)
for k in ('corona', 'cuore', 'tagline'):
    other |= ndi.binary_dilation(to4(raw[k]), disk(3*S))
roi &= ~other

yellow = (R > 140) & (G > 75) & (B < 135) & (R - B > 70)
rg = ndi.gaussian_filter(R - G, 1.5*S/2)
strong = (rg > 30) & ~yellow
weak = (rg > 11) & (ndi.gaussian_filter(R, S) > 1.8*ndi.gaussian_filter(G, S) + 2)
lab_w, _ = ndi.label(weak | strong)
redish = np.isin(lab_w, np.unique(lab_w[strong])) & (lab_w > 0) & ~yellow
bright = (L > 125) & (B > 95) & ~yellow

# --- lettere "Mordimi": componenti chiari NON circondati dal rosso
lab, n = ndi.label(bright & roi)
letters = np.zeros_like(bright); teeth_hl = np.zeros_like(bright)
red_d = ndi.binary_dilation(redish, iterations=3*S)
for i, sl in enumerate(ndi.find_objects(lab), 1):
    comp = lab == i
    if comp.sum() < 6*S*S: continue
    ring = ndi.binary_dilation(comp, iterations=3*S) & ~comp
    frac_red = redish[ring].mean(); frac_yel = yellow[ring].mean()
    cy = np.nonzero(comp)[0].mean()/S + Y0
    if frac_red < 0.25 and frac_yel < 0.4 and 110 < cy < 300: letters |= comp
    elif cy < 300: teeth_hl |= comp
letters = ndi.binary_closing(letters, disk(int(1.5*S)))
letters = fill_small_holes(letters, 40*S*S)
letters = remove_small(letters, 20*S*S)

# --- striscia rossa sotto la scritta
yy, xx = np.mgrid[0:H, 0:W]
zone = (yy/S + Y0 > 262) & (xx/S + X0 > 215)
under = redish & (chroma > 40) & zone & roi & ~ndi.binary_dilation(letters, iterations=S)
under = remove_small(ndi.binary_opening(under, disk(S)), 200*S*S)
under = fill_small_holes(ndi.binary_closing(under, disk(2*S)), 400*S*S)

# --- illustrazione: bocca + denti + pizza
illu = ((redish | yellow) & ~zone | teeth_hl) & roi & ~letters
illu = ndi.binary_opening(illu, disk(S//2 + 1))
illu = remove_small(illu, 60*S*S)
illu = fill_small_holes(ndi.binary_closing(illu, disk(S)), 25*S*S)

np.savez_compressed(f'{base}/ritagli/logo_maschere_4x.npz', letters=letters, under=under,
                    illu=illu, up=up.astype(np.uint8), meta=np.array([X0, Y0, S]))
# controllo visivo
dbg = np.zeros((H, W, 3), np.uint8) + np.array([30, 160, 60], np.uint8)
dbg[illu] = (200, 60, 60); dbg[under] = (60, 60, 220); dbg[letters] = (250, 240, 200)
Image.fromarray(dbg).resize((W//2, H//2)).save(sys.argv[2])
