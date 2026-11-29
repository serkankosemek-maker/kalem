"""KALEM paketini üretir: python kalem.py ../fonts  →  fonts/ttf ve fonts/woff2 (4 font)

Tek iskelet, dört kalem. Harfler iskelet.py'de (ve ek.py'de, GF Latin Core eksikleri) çizgi, yay ve nokta olarak
tanımlıdır; grafik.py'deki dört kalem onları kalınlaştırır:
  Kalem Serit     paralel şeritler
  Kalem Kesik     şablon (stencil); her iç boşluğa köprü
  Kalem Kontrast  geniş uçlu kalem, kalın-ince
  Kalem Lokum     yuvarlak, şişkin
Tek harf biçimlidir (küçük harfler büyük harflerin aynısı). Türkçede i, locl ile noktalı İ olur. Aksanlar ve küçük
işaretler (ek.THIN) ince aksan kalemiyle çizilir. Birleşen aksanlar sıfır genişliklidir; ccmp, mark ve mkmk ile oturur.
İç adlar ASCII'dir (Google Fonts kuralı); herkese açık yazım "Kalem Şerit"."""
import os, sys, unicodedata
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.ttLib import TTFont, newTable
from fontTools.ttLib.tables import ttProgram
from shapely import affinity
from iskelet import S, A
import ek
S.update(ek.E)
import grafik as g

VERSION = '1.000'  # Google Fonts en az 1.000 ister; herkese açık ad sürümsüz
REPO = 'https://github.com/serkankosemek-maker/kalem'
UPM, CAP = g.UPM, g.CAP                 # 1000 birim/em, büyük harf 700
ASC, DESC = 1050, -200                  # satır aralığı 1,25 em; üst sınır aksanlı büyük harfleri (À) kapsar
FAMILIES = [('Serit', 'Kalem Serit', 'Kalem Serit: letters drawn with parallel stripes.'),
            ('Kesik', 'Kalem Kesik', 'Kalem Kesik: a stencil display face with bridges cut through every counter.'),
            ('Kontrast', 'Kalem Kontrast', 'Kalem Kontrast: a broad-nib display face, thick and thin.'),
            ('Lokum', 'Kalem Lokum', 'Kalem Lokum: round, plump and playful.')]
TOP_MARKS = [m for m in ek.MARKS if m not in ('0326', '0327', '0328')]

def placed(geom, w):
    """grafik.place ile aynı; ek olarak iskeletin x kaymasını döndürür (aksan bağlantı noktaları için)."""
    if geom.is_empty: return geom, w + 2 * g.SB, g.SB
    shift = g.SB - geom.bounds[0]
    gg, adv = g.place(geom, w)
    return gg, adv, shift

def build(pen_name, family, desc, path):
    pen = g.PENS[pen_name]
    cs = g.charset()
    geoms, cmap, names, anchors = {}, {32: 'space', 0xA0: 'space'}, {}, {}
    for ch, key in cs.items():
        if key[0] == 'alias': continue
        n = g.gname(ch)
        if key[0] == 'base' and ch in ek.THIN:
            w, L, P = S[ch]; geo = pen([list(l) for l in L], P, acc=True)
        else:
            geo, w = g.geometry(key, pen)
        geo, adv, shift = placed(geo, w)
        geoms[n] = (geo, adv); cmap[ord(ch)] = n; names[ch] = n
        if key[0] == 'base' and ch.isalpha():
            ogon = (w - 0.16 + shift) if True else None
            anchors[n] = ((w / 2 + shift) * CAP, ogon * CAP)
    for ch, key in cs.items():
        if key[0] == 'alias' and key[1] in names: cmap[ord(ch)] = names[key[1]]
    # aralıklı aksanlar
    for ch, m in ek.SPACING.items():
        aL, aP = A[m]; dy = ek.SPACING_DY.get(ch, 0)
        geo = pen([[(x + 0.25, y + dy) for x, y in l] for l in aL], [(x + 0.25, y + dy) for x, y in aP], acc=True)
        n = g.gname(ch); geo, adv, _ = placed(geo, 0.5); geoms[n] = (geo, adv); cmap[ord(ch)] = n; names[ch] = n
    # birleşen aksanlar: sıfır genişlik, x = 0 merkezli
    marks = {}
    for m in ek.MARKS:
        aL, aP = A[m]; geo = pen([list(l) for l in aL], aP, acc=True)
        n = g.gname(chr(int(m, 16))); geoms[n] = (geo, 0); cmap[int(m, 16)] = n; marks[m] = n
        b = geo.bounds; anchors[n] = b
    # Türkçe i: I'nın kopyası; TRK'de noktalı İ olur
    geoms['i.uc'] = geoms[names['I']]; cmap[ord('i')] = 'i.uc'

    order = ['.notdef', 'space'] + [n for n in geoms]
    glyphs, hm = {}, {}
    p = TTGlyphPen(None); p.moveTo((50, 0)); p.lineTo((50, 700)); p.lineTo((450, 700)); p.lineTo((450, 0)); p.closePath()
    p.moveTo((100, 50)); p.lineTo((400, 50)); p.lineTo((400, 650)); p.lineTo((100, 650)); p.closePath()
    glyphs['.notdef'] = p.glyph(); hm['.notdef'] = (500, 50)
    glyphs['space'] = TTGlyphPen(None).glyph(); hm['space'] = (round(0.32 * CAP), 0)
    for n in order[2:]:
        geo, adv = geoms[n]; glyphs[n] = g.to_glyph(geo); hm[n] = (round(adv * CAP), 0)
    fb = FontBuilder(UPM, isTTF=True)
    fb.setupGlyphOrder(order); fb.setupCharacterMap(cmap); fb.setupGlyf(glyphs)
    glyf = fb.font['glyf']
    for n in order:
        gg = glyf[n]; gg.recalcBounds(glyf); hm[n] = (hm[n][0], gg.xMin if gg.numberOfContours else 0)
    fb.setupHorizontalMetrics(hm); fb.setupHorizontalHeader(ascent=ASC, descent=DESC, lineGap=0)
    gl = [glyf[n] for n in order if glyf[n].numberOfContours]
    ymax, ymin = max(x.yMax for x in gl), min(x.yMin for x in gl)
    ps = family.replace(' ', '') + '-Regular'
    fb.setupNameTable({'copyright': f'Copyright 2026 The Kalem Project Authors ({REPO})',
                       'familyName': family, 'styleName': 'Regular', 'uniqueFontIdentifier': f'{VERSION};BKYP;{ps}',
                       'fullName': f'{family} Regular', 'version': f'Version {VERSION}', 'psName': ps,
                       'manufacturer': 'barkodyap.com', 'designer': 'Serkan KÖSEMEK', 'description': desc,
                       'vendorURL': REPO, 'designerURL': 'https://barkodyap.com',
                       'licenseDescription': 'This Font Software is licensed under the SIL Open Font License, Version 1.1. '
                                             'This license is available with a FAQ at: https://openfontlicense.org',
                       'licenseInfoURL': 'https://openfontlicense.org'}, mac=False)
    fb.setupOS2(version=4, usWeightClass=400, usWidthClass=5, fsType=0, achVendID='BKYP', fsSelection=0x40 | 0x80,
                sTypoAscender=ASC, sTypoDescender=DESC, sTypoLineGap=0, usWinAscent=max(ASC, ymax),
                usWinDescent=max(-DESC, -ymin), sxHeight=CAP, sCapHeight=CAP, usDefaultChar=0, usBreakChar=32)
    fb.setupPost(isFixedPitch=0, underlinePosition=-120, underlineThickness=50)
    fb.setupHead(unitsPerEm=UPM, fontRevision=float(VERSION))
    prep = newTable('prep'); prep.program = ttProgram.Program()
    prep.program.fromAssembly(['PUSHW[ ]', '511', 'SCANCTRL[ ]', 'PUSHB[ ]', '4', 'SCANTYPE[ ]']); fb.font['prep'] = prep
    gasp = newTable('gasp'); gasp.version = 1; gasp.gaspRange = {0xFFFF: 0x000F}; fb.font['gasp'] = gasp
    addOpenTypeFeaturesFromString(fb.font, features(names, marks, anchors, cs))
    os2 = fb.font['OS/2']; os2.recalcUnicodeRanges(fb.font); os2.recalcCodePageRanges(fb.font)
    os2.usFirstCharIndex = min(cmap); os2.usLastCharIndex = max(c for c in cmap if c < 0x10000)
    fb.font['head'].created = fb.font['head'].modified = 0x0000_0000_E3C2_5A80
    fb.save(path)
    f = TTFont(path, recalcTimestamp=False); f.flavor = 'woff2'
    f.save(path.replace('/ttf/', '/woff2/').replace('.ttf', '.woff2'))
    return len(order)

def features(names, marks, anchors, cs):
    def grp(chars): return ' '.join(names[c] for c in chars if c in names)
    fea = 'languagesystem DFLT dflt;\nlanguagesystem latn dflt;\nlanguagesystem latn TRK;\n'
    fea += 'feature locl { script latn; language TRK; sub i.uc by Idotaccent; } locl;\n'
    # kern: tek harf biçimli olduğu için yalnızca büyük harf biçimleri (küçük harfler aynı glifi kullanır)
    K = int(0.08 * CAP)
    fea += (f"@KT = [{grp('TŤŢȚŦ')}]; @KV = [{grp('VW')}]; @KY = [{grp('YÝŸŶ')}]; @KL = [{grp('LĹĻĽŁ')}];\n"
            f"@KA = [{grp('AÀÁÂÃÄÅĀĂĄ')}]; @KF = [{grp('FP')}]; @KO = [{grp('OÒÓÔÕÖØŌŎŐQCÇĆĈĊČGĜĞĠĢ')}];\n"
            f"@KP = [{grp('.,…‚„')}]; @KQ = [{grp(chr(39) + chr(34) + '’”‘“')}];\n"
            'feature kern {\n'
            f'  pos @KT @KA -{K}; pos @KA @KT -{K}; pos @KV @KA -{K}; pos @KA @KV -{K}; pos @KY @KA -{K}; pos @KA @KY -{K};\n'
            f'  pos @KT @KP -{K}; pos @KV @KP -{K}; pos @KY @KP -{K}; pos @KF @KP -{K}; pos @KF @KA -{K // 2};\n'
            f'  pos @KL @KT -{K}; pos @KL @KV -{K}; pos @KL @KY -{K}; pos @KL @KQ -{K};\n'
            f'  pos @KT @KO -{K // 2}; pos @KO @KT -{K // 2}; pos @KV @KO -{K // 2}; pos @KO @KV -{K // 2}; pos @KY @KO -{K // 2}; pos @KO @KY -{K // 2};\n'
            '} kern;\n')
    # ccmp: harf + birleşen aksan → hazır aksanlı harf (ayrık yazılmış metin de doğru görünür)
    mk = {chr(int(m, 16)): n for m, n in marks.items()}
    ligs = []
    for ch, key in cs.items():
        if key[0] != 'comp' or ch not in names: continue
        base, m = key[1], chr(int(key[2], 16))
        if base in names and m in mk: ligs.append(f'  sub {names[base]} {mk[m]} by {names[ch]};')
    fea += 'feature ccmp {\n' + '\n'.join(ligs) + '\n} ccmp;\n'
    # mark / mkmk: üst aksanlar büyük harf tepesine (1.0), alt aksanlar taban çizgisine
    top = [n for m, n in marks.items() if m in TOP_MARKS]; bot = [n for m, n in marks.items() if m not in TOP_MARKS]
    for m, n in marks.items():
        cls = '@TOP' if m in TOP_MARKS else '@BOT'; y = CAP if m in TOP_MARKS else 0
        x = 0 if m != '0328' else int(0.08 * CAP)
        fea += f'markClass {n} <anchor {x} {y}> {cls};\n'
    pos = []
    for n, a in anchors.items():
        if n in top or n in bot: continue
        cx, ox = int(a[0]), int(a[1])
        pos.append(f'  pos base {n} <anchor {cx} {CAP}> mark @TOP <anchor {cx} 0> mark @BOT;')
    pos.append(f"  pos base i.uc <anchor {int(anchors[names['I']][0])} {CAP}> mark @TOP <anchor {int(anchors[names['I']][0])} 0> mark @BOT;")
    fea += 'feature mark {\n' + '\n'.join(pos) + '\n} mark;\n'
    mm = []
    for m, n in marks.items():
        b = anchors[n]
        if m in TOP_MARKS: mm.append(f'  pos mark {n} <anchor 0 {int(b[3] * CAP) + 30}> mark @TOP;')
        else: mm.append(f'  pos mark {n} <anchor 0 {int(b[1] * CAP) - 30}> mark @BOT;')
    fea += 'feature mkmk {\n' + '\n'.join(mm) + '\n} mkmk;\n'
    bases = [n for n in names.values() if n not in top + bot] + ['i.uc']
    fea += f"table GDEF {{ GlyphClassDef [{' '.join(sorted(set(bases)))}], , [{' '.join(top + bot)}], ; }} GDEF;\n"
    return fea

if __name__ == '__main__':
    # feaLib tabloları kümelerin sırasına göre yerleştirir; sabit hash tohumu her derlemede bayt bayt aynı dosyayı verir
    if os.environ.get('PYTHONHASHSEED') != '0':
        os.environ['PYTHONHASHSEED'] = '0'; os.execv(sys.executable, [sys.executable] + sys.argv)
    out = sys.argv[1] if len(sys.argv) > 1 else '../fonts'
    os.makedirs(out + '/ttf', exist_ok=True); os.makedirs(out + '/woff2', exist_ok=True)
    for pen, fam, desc in FAMILIES:
        ps = fam.replace(' ', '') + '-Regular'
        print(ps, build(pen, fam, desc, f'{out}/ttf/{ps}.ttf'), 'glif')
