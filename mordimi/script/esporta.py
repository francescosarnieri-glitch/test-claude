# SVG -> PDF (vettoriale) + anteprima PNG su fondo verde e su nero.
import sys, io, cairosvg
from PIL import Image
svg = sys.argv[1]; stem = svg[:-4]; prev = sys.argv[2]
cairosvg.svg2pdf(url=svg, write_to=stem + '.pdf')
png = cairosvg.svg2png(url=svg, scale=float(sys.argv[3]) if len(sys.argv) > 3 else 1.0)
im = Image.open(io.BytesIO(png)).convert('RGBA')
for name, col in (('verde', (40, 200, 70)), ('nero', (0, 0, 0))):
    bg = Image.new('RGBA', im.size, col + (255,)); bg.alpha_composite(im)
    bg.convert('RGB').save(f'{prev}_{name}.png')
print(im.size)
