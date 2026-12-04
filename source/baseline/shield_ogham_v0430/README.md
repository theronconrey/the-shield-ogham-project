# Modern Compact Shield Ogham — development build 0.100

The Shield Ogham Project. Designer: Theron Conrey, https://conrey.org.

Run locally with Python 3:

    python3 -m venv .venv
    source .venv/bin/activate
    pip install -r requirements.txt
    python build.py
    mkdir -p ~/.local/share/fonts/ModernCompactShieldOgham
    cp dist/*.ttf ~/.local/share/fonts/ModernCompactShieldOgham/
    fc-cache -f

Alternatively install the TTC alone, not alongside the static faces.

The build creates four static TTFs, a TTC and a validation report. Latin upper/lowercase and native Ogham letters share glyphs; V aliases F, NG is a discretionary ligature (uppercase only). Space, nonbreaking space and Ogham space have a continuous 35-unit stemline. Other unsupported characters use application fallback. Ornamented faces use a distinct legacy family name for compatibility and share typographic family naming. Vendor URL and legacy Mac ID 18 omitted. The original JSON is embedded in GEOM with SHA-256 in HASH.

The geometry is the saved development master, not a certified historical transcription. No visual shaping, macOS/Windows installation, physical tattoo proof, variable font, feather markers, or comprehensive FontBakery checks yet. Outlines are polygonal approximations of source paths. The variable-font build is deferred pending compatible outline topology. The audit checks dots against strokes, other dots and stemline at Bold, not all stroke geometry. Copyright attribution and reserved name are proposed for owner confirmation before redistribution. Font geometry intended under OFL-1.1; build script GPL-3.0-or-later.

## Variable font development build 0.200

The original static build remains available. To build the variable TTF and run the proof tests:

    pip install -r requirements.txt
    python build.py
    python variable.py
    python test_fonts.py

`dist/ModernCompactShieldOgham-VF.ttf` has wght 400–700 and ORNM 0–1 (substitution at 0.5), with four named instances. The variable masters use compatible, intentionally overlapping contours; static fonts use unioned contours. Fontconfig reports all four named instances. Use either the VF, the TTC, or the individual static faces, rather than installing all together. Static faces retain version 0.100. The test script requires Pillow with RAQM support and DejaVu Sans for specimen labels; its specimen path can be adjusted for your system. At some raster sizes a faint hairline can appear between adjacent stemline segments due to rasterization. No outline overlap across glyph advances has been introduced. The historical and tattoo-size checks, feather markers, and full platform/FontBakery checks remain outstanding. Copyright and reserved-name notices remain proposals pending owner confirmation.

## v0.300 stemline correction

Both static and variable compilers extend the stemline 5 design units (60 font units) beyond each advance boundary. Adjacent segments overlap by 10 design units; glyph advances, glyph skeletons, dots, and space width remain unchanged. This also extends exposed line ends by 5 units. Run `python test_stemline.py` after both builds to verify boundary coverage and raster continuity. Small-size grayscale antialiasing variation remains possible, especially with separate glyph compositing. No cross-platform guarantee is implied.

## v0.400 terminal update
Five opening/closing pairs: diamond `[ ]`, feather `< >`, circle `( )`, double feather `{ }`, minimal backtick/vertical bar. Native U+169B/U+169C retain feathers. `ss01` changes keyboard diamonds to feathers; `ss02`–`ss05` change native feathers to circle, double, minimal and diamond respectively. Terminal advance is 70 design units; stemline overlaps on the connecting side only. Run `python test_terminals.py` after compiling (requires numpy, Pillow with RAQM). Existing alphabet.json is unchanged. Tests cover 150 terminal join renders, keyboard and native mappings and stylistic substitutions. No macOS/Windows testing or full FontBakery validation.

## v0.430
Space-width separators: colon = two 14-unit dots; semicolon = two 14-unit crosses; X/x = one 14-unit cross. Crosses have horizontal cuts and follow weight. Run python test_separators.py.
