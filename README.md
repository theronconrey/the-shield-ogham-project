![THERON MAQI THERON AVI THERON in Modern Compact Shield Ogham](docs/banner.png)

# The Shield Ogham Project

The Shield Ogham Project develops **Modern Compact Shield Ogham**, an open font that renders the Ogham alphabet in a shield-style form inspired by the Shield Ogham example in the Book of Ballymote. It covers the native Ogham letters (U+1681–U+1694) and the feather marks, with Latin keyboard aliases, selectable terminal styles, and an optional ornament mode that fills negative space with dots. The font ships as static TTFs, a TrueType Collection and a variable font, released under the SIL Open Font License. The alphabet is a modern design convention, not a claim of historical accuracy or certification. Each build and check is recorded as durable evidence in a local SQLite ledger.

## Primary and scholarly references

The principal reference for this project is **folio 170r**, specifically the Shield Ogham example reproduced as Figure 2 in Deborah Hayden's University of Glasgow article. Shield Ogham places the strokes above the stemline, using curved forms in different orientations to distinguish letter groups. Hayden explains that these forms resemble the boss of a shield. The first group, B L F S N, uses upward-facing arches.

| Reference | Use |
| --- | --- |
| [Deborah Hayden, In Lebor Ogaim, ‘The Book of Ogam’ (29 June 2022), OG(H)AM research project, University of Glasgow](https://ogham.glasgow.ac.uk/index.php/2022/06/29/in-lebor-ogaim-the-book-of-ogam/) | **Start here.** Figure 2 reproduces the Shield Ogham manuscript example; the accompanying discussion explains its structure. Figure 5 shows other circular variants. |
| [Irish Script on Screen: Book of Ballymote, RIA MS 23 P 12](https://www.isos.dias.ie/RIA/RIA_MS_23_P_12.html) | Primary manuscript catalogue and digitized folios. Locate folio 170r for the fullest available context. |
| [TITUS, Goethe University Frankfurt: The Ogham Script and Its Usage](https://titus.uni-frankfurt.de/didact/idg/kelt/ogamabb.htm) | Secondary alphabet charts, including Shield Ogham. Cross-check glyph identification against the manuscript. |
| [George Calder (ed. and trans.), Auraicept na n-Éces: The Scholars' Primer (1917)](https://archive.org/details/auraicept00calduoft) | Historical edition and translation of the Ogham tract and related grammatical texts. |
| [University College Cork, CELT: Calder edition bibliographic information](https://celt.ucc.ie/published/G502003/header.html) | Electronic edition provenance. |
| [Damian McManus, A Guide to Ogam (1991), National Library of Ireland catalogue](https://catalogue.nli.ie/Record/vtls000004578) | Scholarly background on Ogham, its orthography and inscriptions. This link is a catalogue record, not full text. |
| [Deborah Hayden, The origins of manuscript ogam and medieval Irish grammatical tradition](https://ogham.glasgow.ac.uk/index.php/2022/01/05/the-origins-of-manuscript-ogam-and-medieval-irish-grammatical-tradition/) | Manuscript and grammatical context. |
| [Chantal Kobel, Ogam script and cryptography in the Irish legal manuscript tradition](https://ogham.glasgow.ac.uk/index.php/2023/08/22/ogam-script-and-cryptography-in-the-irish-legal-manuscript-tradition-guest-blog-by-dr-chantal-kobel/) | Wider context for cryptographic Ogham variants. |

Manuscript images are credited to the Royal Irish Academy and Irish Script on Screen (DIAS).

## Alphabet and encoding

The working font maps the four basic letter groups as follows. The orientation column describes the **project's current design convention**, not an independently certified diplomatic transcription of the folio.

| Group | 1 | 2 | 3 | 4 | 5 | Project geometry |
| --- | --- | --- | --- | --- | --- | --- |
| Beithe | B | L | F/V | S | N | Upward nested elliptical arches |
| hÚatha | H | D | T | C | Q | Downward nested V forms |
| Muine | M | G | NG | Z | R | Left-facing chevrons |
| Ailme | A | O | U | E | I | Right-facing chevrons |

The font supports native Ogham U+1681–U+1694 and Latin keyboard aliases. F/V is a project alias; NG may be exposed through a discretionary ligature. The additional *forfeda* are not part of the initial twenty-letter scope. Native opening and closing marks U+169B/U+169C retain feather forms. See the [Unicode Ogham chart](https://www.unicode.org/charts/script/chart_Ogham.html) and [Unicode Standard, chapter 8](https://www.unicode.org/versions/Unicode17.0.0/core-spec/chapter-8/). Shield Ogham does not need a separate Unicode alphabet: the font supplies alternative glyph shapes for the existing characters. Latin aliases are convenience mappings, not automatic translation into historical Irish.

## Modern Compact Shield Ogham

The design is intentionally contemporary: standardized proportions, angular forms, constant-offset curves, optional dotwork, continuous stemlines and controlled optical spacing. These choices must not be presented as medieval manuscript conventions.

| Metric | Design units |
| --- | ---: |
| Nominal glyph width | 108 |
| Cap height | 85 |
| Letter advance before kerning | 140 |
| Stroke pitch | 7 |
| Regular stroke weight | 3.5 |
| Bold stroke weight | 4.25 |
| Ornamental dot diameter | 14 |
| Space/separator advance | 35 |
| Terminal advance | 70 |
| Stemline extension per adjoining side | 5 |

The symbol defines the geometry; ornamentation fills negative space without changing its skeleton or metrics. A letter of n strokes has 5−n decorative dots when ornamentation is enabled. Dot positions must be individually verified. Angular upper terminals are horizontally cut; feather terminals have horizontal upper and lower cuts. Curved tops are preserved. The outer double feather stays detached from the stemline.

### Keyboard punctuation

| Input | Meaning |
| --- | --- |
| `[` / `]` | Diamond opening/closing |
| `<` / `>` | Traditional feathers |
| `(` / `)` | Circular terminals |
| `{` / `}` | Double feathers |
| Backtick / pipe | Minimal opening/closing |
| Space | Stemline only |
| `:` | Two stacked floating dots |
| `;` | Two stacked floating crosses |
| `x` / `X` | Single floating cross |

These punctuation aliases and ornamental separators are modern features. Native Ogham text should be used when script semantics matter.

### Font outputs

- Four static TTF styles: Regular, Bold, Regular Ornamented and Bold Ornamented.
- TTC collection containing those faces.
- Variable TTF with `wght` (400–700) and discrete `ORNM` (0–1) controls.
- Source geometry, specimen renders and validation reports.

Sample inscription: `THERON MAQI THERON AVI THERON`. This is a modern genealogical composition inspired by historical inscription formulae, not an attested medieval text or verified historical inflection of the modern name.

## Testing status and known limits

Results below come from this project's own checks on **Fedora Linux**. Anything marked *not tested* may work, or may not; nobody has looked.

**Tested**

- Rendering and shaping: FreeType and HarfBuzz (through Pillow with Raqm); `hb-shape` old-versus-new comparison over every code point, every ordered pair, the stylistic sets and the variable axes.
- Applications: Firefox 161 (static faces, variable weights, `ORNM`, stylistic sets, terminals) and LibreOffice 26.8 (static faces).
- Font validity: OpenType Sanitizer, and FontBakery 1.1.0 with the Universal, OpenType, Microsoft and Adobe Fonts profiles, unconfigured. Remaining findings are recorded as owner waivers with reasons in the project's evidence database.

**Not tested**

macOS (CoreText), Windows (DirectWrite and GDI), Safari, Chrome, Edge, Microsoft Office, Adobe applications, mobile systems and print workflows. Platform results are **community-reported**: please file a GitHub issue using the *Platform report* form. They are welcome, and they are not a release gate.

**Known limits**

- **`ORNM` needs an application that supports OpenType FeatureVariations.** In LibreOffice 26.8 the variable font's weight axis works but the `ORNM` axis is ignored, so the *Ornamented* instances look plain. Use the static Ornamented faces there. Applications that cannot set custom axes will not expose `ORNM` at all.
- **Spacing opens gaps in the stemline.** The space glyph carries the stemline. Justification, `word-spacing` and `letter-spacing` widen the advance and leave a gap (confirmed in Firefox).
- **Latin `x` and `X` produce a separator, not a letter.** `:` and `;` are also separators. This is by design; use native Ogham characters when script semantics matter.
- **The variable font and the static fonts are close but not identical.** They come from different stroke generators. Measured on the current build: advances equal, bounding boxes within 1 design unit, shape difference at most 3%.
- **Family naming.** The Ornamented static faces are published under the family name *Modern Compact Shield Ogham Orn* in the legacy name fields, because the full name exceeds the 31-character limit some Windows software applies. The complete names are in the typographic name fields.
- **Line spacing in legacy Windows software** (GDI) may look looser than in modern software, because the Windows clipping metrics are larger than the typographic ones. This is inferred from the font's metrics and has not been tested on Windows.

## Development and verification

Use v0.430 as the saved design baseline and v0.460 as the last complete source handoff candidate. Later production corrections must be tracked separately and validated against the exact source and output hashes. Do not equate previous test reports with evidence for a new build.

For each new font family, define its own design contract and required release checks. Historical fidelity, ornamentation, variable axes and physical proof requirements may differ between families.

If a review against the manuscript is ever carried out, it should identify each glyph independently, record stroke count, direction, nesting and stemline relationships, and compare them with the current geometry. Record folio, crop coordinates, source URL, retrieval date, image hash and review findings. Where historical evidence is ambiguous, mark the finding unresolved rather than silently choosing a form.

Run geometric validation, dot clearance checks, build compilation, binary table checks, Unicode and Latin shaping, variable instance tests, kerning and stemline continuity, rasterization, font sanitization and FontBakery. Platform testing is community-reported. Require visual review and physical-size proof where applicable. Log every pass, command, report, artifact and approval in the local SQL evidence database. Publish per-family reports to the dashboard. Release only against an explicit approved manifest.

**Historical status.** The design has not been independently reviewed against the manuscript, and no such review is currently planned. It is a modern interpretation, not a diplomatic transcription, and it makes no claim of historical accuracy. The references above are sources of inspiration, not certification.

## Engineering references

- [OpenType specification](https://learn.microsoft.com/en-us/typography/opentype/spec/) — font structure and conformance.
- [OpenType name table](https://learn.microsoft.com/en-us/typography/opentype/spec/name) — metadata and naming conventions.
- [OpenType Font Variations](https://learn.microsoft.com/en-us/typography/opentype/spec/otvaroverview) — variable font architecture.
- [FontTools documentation](https://fonttools.readthedocs.io/) — compilation and inspection.
- [FontBakery documentation](https://fontbakery.readthedocs.io/) — production checks.
- [HarfBuzz documentation](https://harfbuzz.github.io/) — shaping and feature tests.
- [FreeType documentation](https://freetype.org/freetype2/docs/) — rasterization and font inspection.
- [OpenType Sanitizer](https://github.com/khaledhosny/ots) — binary sanitization.

## Project identity and licensing

- Foundry / manufacturer (name ID 8): **Fimbul Foundry**, [fimbulfoundry.com](https://fimbulfoundry.com) (vendor URL, name ID 11). Vendor ID `FMBL`: registration requested from Microsoft, not yet confirmed.
- Project: **The Shield Ogham Project**.
- Typeface: **Modern Compact Shield Ogham**.
- Designer credit: Theron Conrey; [designer website](https://conrey.org).
- Copyright holder: Theron Conrey. Reserved Font Name: "Modern Compact Shield Ogham".
- Legacy Macintosh compatible name (ID 18) and Macintosh name records: omitted.
- Font and glyph sources: [SIL Open Font License 1.1](https://openfontlicense.org/).
- Build software: [GPL-3.0-or-later](https://www.gnu.org/licenses/gpl-3.0.html).
- Documentation: proposed [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) (not yet decided).

The copyright attribution and Reserved Font Name above are approved and must stay consistent with the license files. Historical alphabet forms and third-party manuscript images must not be claimed as original project artwork. The OFL applies to covered font software, not automatically to artwork produced using it.
