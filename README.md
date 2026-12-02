# Kalem

**One skeleton, four pens.**

![Kalem](documentation/kalem.png)

Kalem (Turkish for "pen") is a package of four display typefaces drawn from one shared skeleton. Every letter is defined once as lines, arcs and dots; four different pens then trace that skeleton, each in its own way. The letters are unicase: lowercase is set with the same capital forms, and in Turkish text the i becomes a dotted İ.

![One skeleton, four pens](documentation/kalem-skeleton.png)

## Family

| Family | Pen |
|---|---|
| **Kalem Şerit** (`Kalem Serit`) | parallel stripes |
| **Kalem Kesik** | stencil: a bridge is cut through every counter |
| **Kalem Kontrast** | broad nib at 35°, thick and thin |
| **Kalem Lokum** | round and plump |

The family names inside the fonts are ASCII; "Şerit" is the Turkish spelling. Each family has one style, Regular.

![Text](documentation/kalem-text.png)

## Specs

- Unicase; cap height 700 units of a 1000-unit em; default line height 1.25 em
- A display face: headlines, posters, packaging, signage
- Latin: Turkish and all Western, Central and Eastern European alphabets (GF Latin Core), plus 14 combining marks
- OpenType: `locl` (Turkish i → İ), `kern`, `ccmp`, `mark`, `mkmk`

## Building

The skeleton is in `sources/iskelet.py` and `sources/ek.py`; the four pens are in `sources/grafik.py` (built on [Shapely](https://shapely.readthedocs.io)). `sources/kalem.py` builds the fonts. With the Shapely version pinned in `requirements.txt`, every build gives byte-identical fonts.

```
cd sources
pip install -r requirements.txt
python kalem.py ../fonts   # writes fonts/ttf and fonts/woff2
```

### UFO sources

`sources/ufo/` holds editable UFO sources for all 4 fonts, for font editors and for the Google Fonts toolchain. They are generated from the Python sources by `sources/ufo.py`, which runs the build and exports every font with its exact OpenType feature code (`features.fea`), so the two never drift apart. Built with fontmake or gftools, the UFOs give the same glyphs, metrics, features and shaping as the Python build.

```
cd sources
python ufo.py ../fonts          # rebuilds the fonts and regenerates the UFO sources
gftools builder config.yaml     # builds the fonts from the UFO sources (Google Fonts toolchain)
```

## License

Copyright 2026 The Kalem Project Authors. This Font Software is licensed under the SIL Open Font License, Version 1.1 (see `OFL.txt`). The license is also available with a FAQ at https://openfontlicense.org

## Author

Serkan KÖSEMEK, Istanbul. More: [barkodyap.com/font](https://barkodyap.com/font)

---

**Türkçe:** Kalem, tek bir iskeletten dört farklı kalemle çizilmiş dört görüntü fontundan oluşan bir pakettir: Şerit, Kesik, Kontrast ve Lokum. Ücretsizdir; SIL Open Font License 1.1 ile kişisel ve ticari işlerde kullanılabilir, değiştirilebilir ve dağıtılabilir.
