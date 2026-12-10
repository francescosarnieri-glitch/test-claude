import sys, io, json, re, cairosvg, numpy as np
from PIL import Image, ImageDraw, ImageFont
base = sys.argv[1]; Z = 3   # px di uscita per px originale
raw = np.load(f'{base}/ritagli/maschere_grezze.npz')
def off(key, M):
    ys, xs = np.nonzero(raw[key]); return max(xs.min()-M, 0), max(ys.min()-M, 0), 6
tj = json.load(open(f'{base}/ritagli/tagline_fit.json'))
pezzi = [('1_logo_mordimi', (25, 12, 4)), ('2_corona', off('corona', 14)), ('3_cuore', off('cuore', 14)),
         ('4_pizza_street_food_amore', (tj['X0'], tj['Y0'], tj['S'])), ('5_non_guardarla_mordila', off('slogan', 12))]
def render(name, scale):
    s = open(f'{base}/vettoriali/{name}.svg').read()
    vx, vy, vw, vh = map(float, re.search(r'viewBox="([^"]*)"', s).group(1).split())
    im = Image.open(io.BytesIO(cairosvg.svg2png(bytestring=s.encode(), output_width=round(vw*scale), output_height=round(vh*scale)))).convert('RGBA')
    return im, vx, vy
W, H = 595*Z, 428*Z
mont = Image.new('RGBA', (W, H), (0, 0, 0, 255)) if len(sys.argv) < 3 else Image.open(f'{base}/sfondo_forex/sfondo_forex.jpg').convert('RGBA').resize((W, H), Image.LANCZOS)
for name, (X0, Y0, S) in pezzi:
    im, vx, vy = render(name, Z/S)
    mont.alpha_composite(im, (round((X0 + vx/S)*Z), round((Y0 + vy/S)*Z)))
orig = Image.open(f'{base}/originale.jpg').convert('RGB').crop((0, 0, 595, 428)).resize((W, H), Image.LANCZOS)
try: f = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 34)
except: f = ImageFont.load_default()
top = Image.new('RGB', (W*2+30, H+60), 'white'); d = ImageDraw.Draw(top)
top.paste(orig, (0, 60)); top.paste(mont.convert('RGB'), (W+30, 60))
d.text((10, 12), 'ORIGINALE', fill='black', font=f); d.text((W+40, 12), 'I 5 PEZZI VETTORIALI MONTATI SU NERO' if len(sys.argv) < 3 else 'SFONDO FOREX + I 5 ADESIVI', fill='black', font=f)
top.save(f'{base}/anteprime/tavola_montaggio' + ('_forex' if len(sys.argv) > 2 else '') + '.png')
# tutti i pezzi su verde
cells = []
for name, (X0, Y0, S) in pezzi:
    im, _, _ = render(name, Z/S)
    g = Image.new('RGBA', im.size, (40, 200, 70, 255)); g.alpha_composite(im); cells.append((name, g.convert('RGB')))
cw = max(c.width for _, c in cells); y = 0
sh = Image.new('RGB', (cw + 40, sum(c.height + 70 for _, c in cells)), 'white'); d = ImageDraw.Draw(sh)
for name, c in cells:
    d.text((20, y + 15), name, fill='black', font=f); sh.paste(c, (20, y + 60)); y += c.height + 70
sh.save(f'{base}/anteprime/tavola_pezzi_verde.png')
print(top.size, sh.size)
