
The principal reference for this project is **folio 170r**, specifically the Shield Ogham example reproduced as Figure 2 in Deborah Hayden's University of Glasgow article. Shield Ogham places the strokes above the stemline, using curved forms in different orientations to distinguish letter groups. Hayden explains that these forms resemble the boss of a shield. The first group, B L F S N, uses upward-facing arches.

## Primary and scholarly references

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

### Related design: Fionn's Window

*Fege Find*, often called Fionn's Window, is a separate variant of manuscript Ogham. Hayden translates its name as Finn's ridge-pole and illustrates it in Figure 5 of the Glasgow article. It is relevant to the original circular artwork that motivated this project, but it is not part of the Shield Ogham alphabet or the current font's required glyph geometry.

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

## Development and verification

Use v0.430 as the saved design baseline and v0.460 as the last complete source handoff candidate. Later production corrections must be tracked separately and validated against the exact source and output hashes. Do not equate previous test reports with evidence for a new build.

For each new font family, define its own design contract and required release checks. Historical fidelity, ornamentation, variable axes and physical proof requirements may differ between families.

The local agent should obtain the manuscript reference, identify each glyph independently, record stroke count, direction, nesting and stemline relationships, and compare them with the current geometry. Record folio, crop coordinates, source URL, retrieval date, image hash and review findings. Where historical evidence is ambiguous, mark the finding unresolved rather than silently choosing a form.

Run geometric validation, dot clearance checks, build compilation, binary table checks, Unicode and Latin shaping, variable instance tests, kerning and stemline continuity, rasterization, font sanitization, FontBakery and platform testing. Require visual review and physical-size proof where applicable. Log every pass, command, report, artifact and approval in the local SQL evidence database. Publish per-family reports to the dashboard. Release only against an explicit approved manifest.

The current design is historically informed but not an independently certified manuscript transcription. Historical verification and cross-platform production validation remain release gates. Automated geometry tests cannot establish historical correctness or tattoo suitability.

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

- Project / manufacturer: **The Shield Ogham Project**.
- Typeface: **Modern Compact Shield Ogham**.
- Designer credit: Theron Conrey; [designer website](https://conrey.org).
- Vendor URL (name ID 11) and legacy Macintosh compatible name (ID 18): omitted.
- Font and glyph sources: [SIL Open Font License 1.1](https://openfontlicense.org/).
- Build software: [GPL-3.0-or-later](https://www.gnu.org/licenses/gpl-3.0.html).
- Documentation: proposed [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).

Final copyright attribution and Reserved Font Name declarations must match the approved license files. Historical alphabet forms and third-party manuscript images must not be claimed as original project artwork. The OFL applies to covered font software, not automatically to artwork produced using it.
