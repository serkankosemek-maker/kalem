import math, os, sys, unicodedata
from shapely.geometry import MultiLineString, MultiPoint, Point, Polygon, MultiPolygon, box
from shapely.geometry.polygon import orient
from shapely.ops import unary_union
from shapely import affinity
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.ttLib import TTFont, newTable
from fontTools.agl import UV2AGL
from iskelet import S, A

UPM, CAP = 1000, 700
ASC, DESC = 950, -250
SB = 0.08
W = 0.17

def gname(ch):
    cp = ord(ch); return UV2AGL.get(cp, 'uni%04X' % cp)

def parts(sk, dx=0.0):
    w, lines, pts = sk
    L = [[(x + dx, y) for x, y in l] for l in lines if len(l) > 1]
    P = [(x + dx, y) for x, y in pts]
    return L, P

# ---------- kalemler ----------
def _lines(L): return MultiLineString(L) if L else None
def holes(g):
    return sum(len(p.interiors) for p in getattr(g, 'geoms', [g]) if not p.is_empty)

def pen_serit(L, P, acc=False):
    if acc: return pen_solid(L, P, 0.07, 'flat')
    ml = _lines(L); g = []
    B = lambda r: (ml.buffer(r, cap_style='flat', join_style='mitre', mitre_limit=1.15) if ml else Polygon()).union(unary_union([Point(p).buffer(r * 1.1) for p in P]) if P else Polygon())
    g.append(B(W).difference(B(W * 0.74))); g.append(B(W * 0.5).difference(B(W * 0.26)))
    return unary_union(g)

def pen_kesik(L, P, acc=False):
    if acc: return pen_solid(L, P, 0.075, 'flat')
    ml = _lines(L)
    g = ml.buffer(W * 1.2, cap_style='flat', join_style='mitre', mitre_limit=1.15) if ml else Polygon()
    if P: g = g.union(unary_union([Point(p).buffer(W * 1.2, cap_style='square') for p in P]))
    gap = 0.045; cuts = []
    for poly in getattr(g, 'geoms', [g]):
        for hole in poly.interiors:
            cx = Polygon(hole).centroid.x
            cuts.append(box(cx - gap, -2, cx + gap, 3))
    return g.difference(unary_union(cuts)) if cuts else g

def pen_kontrast(L, P, acc=False, nib=0.17, ang=35):
    if acc: nib = 0.07
    a = math.radians(ang); nx, ny = math.cos(a) * nib, math.sin(a) * nib
    hulls = []
    for l in L:
        for p, q in zip(l, l[1:]):
            hulls.append(MultiPoint([(p[0] - nx, p[1] - ny), (p[0] + nx, p[1] + ny), (q[0] - nx, q[1] - ny), (q[0] + nx, q[1] + ny)]).convex_hull)
    for p in P:
        hulls.append(Point(p).buffer(nib * 0.9))
    return unary_union(hulls).buffer(0.002)

def pen_lokum(L, P, acc=False):
    if acc: return pen_solid(L, P, 0.085, 'round')
    ml = _lines(L); want = holes(ml.buffer(0.02)) if ml else 0
    r = W * 1.08
    while True:
        g = ml.buffer(r, cap_style='round', join_style='round') if ml else Polygon()
        if P: g = g.union(unary_union([Point(p).buffer(r * 1.05) for p in P]))
        if holes(g) >= want or r < W * 0.6: return g
        r *= 0.93

def pen_solid(L, P, r, cap):
    ml = _lines(L); g = ml.buffer(r, cap_style=cap, join_style='round' if cap == 'round' else 'mitre') if ml else Polygon()
    if P: g = g.union(unary_union([Point(p).buffer(r * 1.2) for p in P]))
    return g

pen_lokum.round = True
PENS = {'Serit': pen_serit, 'Kesik': pen_kesik, 'Kontrast': pen_kontrast, 'Lokum': pen_lokum}

# ---------- karakter seti ----------
LOWER_MAP = {'ß': 'ẞ', 'ĸ': 'K', 'ı': 'I', 'ȷ': 'J', 'ŀ': 'Ŀ', 'ĳ': 'Ĳ', 'ł': 'Ł', 'đ': 'Đ', 'ð': 'Ð', 'þ': 'Þ', 'ø': 'Ø',
             'æ': 'Æ', 'œ': 'Œ', 'ħ': 'Ħ', 'ŧ': 'Ŧ', 'ŋ': 'Ŋ'}
def charset():
    """kod noktası -> (çizim anahtarı) ; çizim anahtarı: ('base', ch) ya da ('comp', base, mark)"""
    out = {}
    for ch in S:
        out[ch] = ('base', ch)
    for c in range(ord('a'), ord('z') + 1):
        out[chr(c)] = ('alias', chr(c).upper())
    for k, v in LOWER_MAP.items(): out[k] = ('alias', v)
    rng = list(range(0xC0, 0x180)) + [0x218, 0x219, 0x21A, 0x21B, 0x1E80, 0x1E81, 0x1E82, 0x1E83, 0x1E84, 0x1E85, 0x1EF2, 0x1EF3, 0x1E9E]
    for cp in rng:
        ch = chr(cp)
        if ch in out: continue
        dec = unicodedata.decomposition(ch).split()
        if len(dec) == 2 and not dec[0].startswith('<'):
            b = chr(int(dec[0], 16)).upper(); m = dec[1]
            if b in S and m in A:
                up = ch.upper() if len(ch.upper()) == 1 else ch
                if up != ch and ord(up) in [ord(x) for x in out] : out[ch] = ('alias', up)
                elif up != ch: out[up] = ('comp', b, m); out[ch] = ('alias', up)
                else: out[ch] = ('comp', b, m)
    return out

ROUND_TOP = set('OCGQS0368929?&@ÆŒ') - set('ÆŒ')
ROUND_BOT = set('OCGQSUJ035689?&@')
def normalize(g, ch, L, pen):
    body = [l for l in L if min(y for _, y in l) > -0.01 and max(y for _, y in l) < 1.01]
    if not body: return g
    ys = [y for l in body for _, y in l]
    if min(ys) > 0.02 or max(ys) < 0.98: return g
    allround = getattr(pen, 'round', False)
    rt = allround or ch in ROUND_TOP; rb = allround or ch in ROUND_BOT
    if not rt: g = g.intersection(box(-5, -5, 5, 1.0)) if not any(max(y for _, y in l) > 1.01 for l in L) else g
    if not rb: g = g.intersection(box(-5, 0.0, 5, 5)) if not any(min(y for _, y in l) < -0.01 for l in L) else g
    bg = pen(body, []) if len(body) < len(L) else g
    y0, y1 = bg.bounds[1], bg.bounds[3]
    t0, t1 = (-0.02 if rb else 0.0), (1.02 if rt else 1.0)
    if y1 - y0 < 1e-6: return g
    k = (t1 - t0) / (y1 - y0)
    return affinity.affine_transform(g, [1, 0, 0, k, 0, t0 - y0 * k])

def geometry(key, pen):
    if key[0] == 'base':
        L, P = parts(S[key[1]]); return normalize(pen(L, P), key[1], L, pen), S[key[1]][0]
    _, b, m = key
    w = S[b][0]; L, P = parts(S[b]); g = normalize(pen(L, P), b, L, pen)
    aL, aP = A[m]
    if m in ('0327', '0326'): dx = w / 2
    elif m == '0328': dx = w - 0.16
    else: dx = w / 2
    if b == 'I' and m not in ('0327', '0326', '0328'): dx = S['I'][0] / 2
    aL = [[(x + dx, y) for x, y in l] for l in aL]; aP = [(x + dx, y) for x, y in aP]
    return unary_union([g, pen(aL, aP, acc=True)]), w

def to_glyph(geom):
    geom = geom.buffer(0)
    polys = [p for p in getattr(geom, 'geoms', [geom]) if not p.is_empty and p.area > 1e-6]
    pen = TTGlyphPen(None)
    for p in polys:
        p = orient(p.simplify(0.0015, preserve_topology=True), sign=-1.0)
        for ring in [p.exterior] + list(p.interiors):
            pts = [(round(x * CAP), round(y * CAP)) for x, y in ring.coords][:-1]
            dedup = [pt for i, pt in enumerate(pts) if pt != pts[i - 1]]
            if len(dedup) < 3: continue
            pen.moveTo(dedup[0]); [pen.lineTo(q) for q in dedup[1:]]; pen.closePath()
    return pen.glyph()

def place(geom, w):
    """sol boşluğu ayarla; (geometri, ilerleme) döndür"""
    if geom.is_empty: return geom, w + 2 * SB
    minx, _, maxx, _ = geom.bounds
    g = affinity.translate(geom, SB - minx, 0)
    return g, (maxx - minx) + 2 * SB

def build_font(family, glyph_geoms, cmap_names, fea, path, desc):
    order = ['.notdef', 'space'] + [n for n in glyph_geoms if n not in ('.notdef', 'space')]
    glyphs, hm = {}, {}
    p = TTGlyphPen(None); p.moveTo((50, 0)); p.lineTo((50, 700)); p.lineTo((450, 700)); p.lineTo((450, 0)); p.closePath()
    p.moveTo((100, 50)); p.lineTo((400, 50)); p.lineTo((400, 650)); p.lineTo((100, 650)); p.closePath()
    glyphs['.notdef'] = p.glyph(); hm['.notdef'] = (500, 50)
    glyphs['space'] = TTGlyphPen(None).glyph(); hm['space'] = (round(0.32 * CAP), 0)
    for n in order[2:]:
        g, adv = glyph_geoms[n]
        glyphs[n] = to_glyph(g); hm[n] = (round(adv * CAP), 0)
    fb = FontBuilder(UPM, isTTF=True)
    fb.setupGlyphOrder(order); fb.setupCharacterMap(cmap_names); fb.setupGlyf(glyphs)
    glyf = fb.font['glyf']
    for n in order:
        gg = glyf[n]; gg.recalcBounds(glyf); hm[n] = (hm[n][0], gg.xMin if gg.numberOfContours else 0)
    fb.setupHorizontalMetrics(hm); fb.setupHorizontalHeader(ascent=ASC, descent=DESC, lineGap=0)
    gl = [glyf[n] for n in order if glyf[n].numberOfContours]
    ymax, ymin = max(g.yMax for g in gl), min(g.yMin for g in gl)
    ps = family.replace(' ', '') + '-Regular'
    fb.setupNameTable({'copyright': f'Copyright 2026 The {family} Project Authors (https://barkodyap.com)',
                       'familyName': family, 'styleName': 'Regular', 'uniqueFontIdentifier': f'0.100;BKYP;{ps}',
                       'fullName': f'{family} Regular', 'version': 'Version 0.100', 'psName': ps,
                       'manufacturer': 'barkodyap.com', 'designer': 'Serkan Kosemek', 'description': desc,
                       'vendorURL': 'https://barkodyap.com', 'designerURL': 'https://barkodyap.com'}, mac=False)
    fb.setupOS2(version=4, usWeightClass=400, usWidthClass=5, fsType=0, achVendID='BKYP', fsSelection=0x40 | 0x80,
                sTypoAscender=ASC, sTypoDescender=DESC, sTypoLineGap=0, usWinAscent=max(ASC, ymax), usWinDescent=max(-DESC, -ymin),
                sxHeight=CAP, sCapHeight=CAP, usDefaultChar=0, usBreakChar=32)
    fb.setupPost(); fb.setupHead(unitsPerEm=UPM, fontRevision=0.1)
    from fontTools.ttLib.tables import ttProgram
    prep = newTable('prep'); prep.program = ttProgram.Program()
    prep.program.fromAssembly(['PUSHW[ ]', '511', 'SCANCTRL[ ]', 'PUSHB[ ]', '4', 'SCANTYPE[ ]']); fb.font['prep'] = prep
    gasp = newTable('gasp'); gasp.version = 1; gasp.gaspRange = {0xFFFF: 0x000F}; fb.font['gasp'] = gasp
    if fea: addOpenTypeFeaturesFromString(fb.font, fea)
    os2 = fb.font['OS/2']; os2.recalcUnicodeRanges(fb.font); os2.recalcCodePageRanges(fb.font)
    os2.usFirstCharIndex = min(cmap_names); os2.usLastCharIndex = min(max(cmap_names), 0xFFFF)
    fb.font['head'].created = fb.font['head'].modified = 0xE3C25A80
    fb.save(path); f = TTFont(path); f.flavor = 'woff2'; f.save(path.replace('/ttf/', '/woff2/').replace('.ttf', '.woff2'))

DESC_ = {'Serit': 'Serit: letters drawn with parallel stripes.', 'Kesik': 'Kesik: a stencil display face with bridges cut through every counter.',
         'Kontrast': 'Kontrast: a broad-nib display face, thick and thin.', 'Lokum': 'Lokum: round, plump and playful.',
         'Kolaj': 'Kolaj: Serit, Kesik, Kontrast and Lokum mixed letter by letter.'}

def family_geoms(pen):
    cs = charset(); geoms = {}; cmap = {32: 'space', 0xA0: 'space'}; keys = {}
    for ch, key in cs.items():
        if key[0] == 'alias': continue
        n = gname(ch); g, w = geometry(key, pen); geoms[n] = place(g, w); cmap[ord(ch)] = n; keys[ch] = n
    for ch, key in cs.items():
        if key[0] == 'alias' and key[1] in keys: cmap[ord(ch)] = keys[key[1]]
    # Türkçe i: ayrı glif + locl
    geoms['i.uc'] = geoms[gname('I')]; cmap[ord('i')] = 'i.uc'
    return geoms, cmap

def main(out):
    os.makedirs(out + '/ttf', exist_ok=True); os.makedirs(out + '/woff2', exist_ok=True)
    allg = {}
    locl = "languagesystem DFLT dflt; languagesystem latn dflt; languagesystem latn TRK;\nfeature locl { script latn; language TRK; sub i.uc by Idotaccent; } locl;\n"
    for fam, pen in PENS.items():
        geoms, cmap = family_geoms(pen); allg[fam] = (geoms, cmap)
        build_font(fam, geoms, cmap, locl, f'{out}/ttf/{fam}-Regular.ttf', DESC_[fam]); print(fam, len(geoms), 'glif')

if __name__ == '__main__': main(sys.argv[1] if len(sys.argv) > 1 else 'rel')
