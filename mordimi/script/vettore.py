# Utilità comuni: maschere morbide -> tracciati vettoriali (Bézier) puliti.
import numpy as np
from scipy import ndimage as ndi
from skimage import measure

def smooth_mask(m, sigma):
    """Maschera binaria -> float liscia (bordo a 0.5)."""
    return ndi.gaussian_filter(m.astype(float), sigma)

def fill_small_holes(m, max_area):
    holes = ndi.binary_fill_holes(m) & ~m
    lab, n = ndi.label(holes)
    if n == 0: return m
    sizes = ndi.sum(holes, lab, range(1, n+1))
    small = np.isin(lab, np.nonzero(sizes <= max_area)[0] + 1)
    return m | small

def remove_small(m, min_area):
    lab, n = ndi.label(m)
    if n == 0: return m
    sizes = ndi.sum(m, lab, range(1, n+1))
    return np.isin(lab, np.nonzero(sizes >= min_area)[0] + 1)

def disk(r):
    y, x = np.ogrid[-r:r+1, -r:r+1]
    return x*x + y*y <= r*r

def _rdp(pts, eps):
    if len(pts) < 3: return pts
    a, b = pts[0], pts[-1]
    ab = b - a; n = np.hypot(*ab)
    if n == 0: d = np.hypot(*(pts - a).T)
    else: d = np.abs(ab[0]*(pts[:,1]-a[1]) - ab[1]*(pts[:,0]-a[0])) / n
    i = int(np.argmax(d))
    if d[i] > eps:
        l = _rdp(pts[:i+1], eps); r = _rdp(pts[i:], eps)
        return np.vstack([l[:-1], r])
    return np.vstack([a, b])

def _closed_rdp(pts, eps):
    # spezza il contorno chiuso in due metà per l'RDP
    k = len(pts)//2
    a = _rdp(pts[:k+1], eps); b = _rdp(np.vstack([pts[k:], pts[:1]]), eps)
    return np.vstack([a[:-1], b[:-1]])

def _ring_to_path(pts, eps, corner_deg):
    p = _closed_rdp(pts, eps)
    n = len(p)
    if n < 3: return ''
    # angoli: dove la svolta è forte, niente smussatura (angolo vivo)
    out = [f'M{p[0][0]:.2f},{p[0][1]:.2f}']
    for i in range(n):
        p0, p1, p2, p3 = p[i-1], p[i], p[(i+1) % n], p[(i+2) % n]
        def sharp(a, b, c):
            v1 = b - a; v2 = c - b
            c_ = np.dot(v1, v2) / (np.hypot(*v1)*np.hypot(*v2) + 1e-9)
            return np.degrees(np.arccos(np.clip(c_, -1, 1))) > corner_deg
        t1 = (p2 - p0)/6 if not sharp(p0, p1, p2) else (p2 - p1)/6
        t2 = (p3 - p1)/6 if not sharp(p1, p2, p3) else (p2 - p1)/6
        c1 = p1 + t1; c2 = p2 - t2
        out.append(f'C{c1[0]:.2f},{c1[1]:.2f} {c2[0]:.2f},{c2[1]:.2f} {p2[0]:.2f},{p2[1]:.2f}')
    return ''.join(out) + 'Z'

def trace(soft, level=0.5, eps=0.7, corner_deg=70, min_len=12, offset=(0, 0), scale=1.0):
    """Contorni sub-pixel della maschera morbida -> 'd' di un path SVG (fill-rule evenodd)."""
    pad = np.pad(soft, 2)
    rings = measure.find_contours(pad, level)
    parts = []
    for r in rings:
        if len(r) < min_len: continue
        xy = np.c_[r[:, 1] - 2, r[:, 0] - 2]
        if np.allclose(xy[0], xy[-1]): xy = xy[:-1]
        xy = xy*scale + np.array(offset)
        parts.append(_ring_to_path(xy, eps*scale, corner_deg))
    return ''.join(parts)


def pixel_veri(rgb, inner, area, d, ident, q=93):
    """Immagine dei pixel originali (rgb, stessa griglia del vettoriale) ritagliata dal tracciato d.
    I pixel fuori da 'inner' prendono il colore interno più vicino (così il fondo non entra dai bordi)."""
    import base64, io
    from PIL import Image
    _, (iy, ix) = ndi.distance_transform_edt(~inner, return_indices=True)
    px = np.asarray(rgb)[iy, ix].astype(np.uint8)
    ys, xs = np.nonzero(area)
    x0, y0, x1, y1 = xs.min(), ys.min(), xs.max()+1, ys.max()+1
    buf = io.BytesIO(); Image.fromarray(px[y0:y1, x0:x1]).save(buf, 'JPEG', quality=q)
    b = base64.b64encode(buf.getvalue()).decode()
    return (f'<clipPath id="taglio-{ident}"><path clip-rule="evenodd" d="{d}"/></clipPath>'
            f'<image id="{ident}" clip-path="url(#taglio-{ident})" x="{x0}" y="{y0}" width="{x1-x0}" height="{y1-y0}" '
            f'preserveAspectRatio="none" xlink:href="data:image/jpeg;base64,{b}"/>')
