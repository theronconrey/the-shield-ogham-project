# Plan: resolving the FontBakery findings on v0.460 (revision 2, after review)

Status: **Owner decisions of 2026-12-04 recorded; implemented in `source/working/shield_ogham_v0460_w2` (local commits).** Approved: Group A as a group; B2(b); B3(a); B1 adopt; B4/B5/B6 waivers; B7 remove `break` (purpose unknown to the owner). B8 still open. Implemented: A1-A5 (one commit), B2, B7, B1. Done since: evidence database and `tools/ledger.py`, 16 waivers recorded by the owner (code_pages, whitespace_ink, contour_count, avar, VF name length), B8 vendor ID FMBL, static-vs-VF tolerance test, hb-shape old-vs-new matrix (0 differences in 112 configurations x 6320 strings), all recorded in run 5. Not yet done: Microsoft/Adobe FontBakery profiles, vendor-ID registration, macOS/Windows testing. Note: A5 instance names use 'Ornamented Regular' (not 'Ornamented') to match the statics exactly. Subject: Modern Compact Shield Ogham, six binaries built from w1 (4 static TTFs, TTC, VF). Revision 2 folds in two independent adversarial reviews by font-maker agents, who ran prototypes on copies; items they ran are marked **V**, inferences **I**.

## 1. Verified facts

**The fonts (measured)**
- Name tables carry platform 3 **and** platform 1 (Mac) records in every file. In the VF the platform-1 copies include name IDs 261-272 (added by `names.addName` and varLib, not by `setupNameTable`) **(V)**.
- Statics have ID16/ID17 already. Only the two Ornamented statics fail the name-length check (ID1 = 38 chars); Regular and Bold pass **(V)**.
- VF instance names read "Regular", "Bold", "Regular Ornamented", "Bold Ornamented"; the statics read "Ornamented Regular/Bold" (ID17). PostScript names disagree the same way **(V)**.
- VF STAT: wght Regular 400 and Bold 700; ORNM Plain 0 and Ornamented 1, all Format 1; no linked value on Regular **(V)**.
- OS/2 is **version 3**; fsSelection bit 7 is only defined from version 4, so setting it on a v3 table is silently ignored by Windows **(V, fontTools warns)**. Ogham range bit already set. Code pages 0, PANOSE 0, vendor `????`, sxHeight 0, sCapHeight 1020.
- Extremes: static yMin Regular -321, Bold -326; VF yMin -322 (wght 400), -324 (550), -327 (wght 700); ORNM changes no bounds. **The family needs usWinDescent 327.** yMax at most 1046 **(V)**.
- `.notdef`: 0 contours, advance 1680, not in cmap. `space`: one 42-unit stemline contour spanning x -60..480 on a 420 advance, mapped at U+0020, U+00A0 and U+1680. `break`: empty glyph, advance 420, in glyph order only (`['.notdef','space','break']` in both build scripts and the v0.430 baseline), no cmap, GSUB, GPOS, kerning class or test reference **(V)**.
- The VF stem width is linear in wght within about 1 unit (space stem: 42, 44, 47, 50, 52 at 400/475/550/625/700) **(V)**.
- ORNM works only through `rvrn` FeatureVariations. `hb-shape`: 0.49 gives base glyphs; 0.5, 0.51 and 1 give `.orn` glyphs (threshold inclusive at 0.5) **(V)**.
- Two builds with `TZ=UTC SOURCE_DATE_EPOCH=0` produce identical hashes for all six files **(V)**.
- **The VF and the statics are not outline-identical, but are close.** `variable.py` has its own analytic stroke generator, separate from `build.py`'s shapely one. Measured on w2 with `tools/vf_static_tolerance.py` (nonzero-winding fills, VF pinned at the matching wght and ORNM): advances equal, bounding boxes within 1 unit, shape difference at most 3.0% (diamond.open Regular), 1.2% at Bold. An independent FreeType rasterization of N, S, F, L, B at Bold agreed (0.6-2.6% XOR). **Correction:** revision 2 of this plan quoted 9-11% differences from a reviewer; that does not reproduce and is withdrawn. The spec's endpoint equivalence is still a tolerance test, now automated (advance 0, bbox 3 units, shape 12%).

**FontBakery 1.1.0 (installed source and runs)**
- `name/family_and_style_max_length`: ID1 limit 31 after stripping a trailing RIBBI word. For a font with fvar+STAT it also checks "family + every non-elidable STAT value, skipping Regular/Italic". Today that is "...Ogham Bold Ornamented" (43). **Making Ornamented elidable still fails ("...Ogham Bold", 32); making both elidable passes only by erasing "Bold" from composed names, which is wrong.** With a 27-char family no honest STAT passes; it needs <=26 chars for Bold alone or <=15 for Bold Ornamented **(V)**.
- Microsoft-profile checks `name_length_req`, `instances_name_length_req` also fail for the same reason **(V)**.
- `whitespace_ink` exempts only U+1680 **(V, source)**. `smart_dropout` expects prep `B8 01FF 85 B0 04 8D` **(V)**. `win_ascent_and_descent` fails if usWinDescent < abs(head.yMin) **(V)**.
- Running statics and the VF together produces false failures (`bold_italic_unique_for_nameid1`, `varfont/family_axis_ranges`). Run statics as one family and the VF separately **(V)**.
- Config `overrides` replaces the reported status, hiding the raw FAIL. We never use it **(V, source)**.
- `contour_count` is skipped on the VF; on the statics it flags only Ogham-alias Latin glyphs, punctuation and terminal glyphs, and `space` **(V)**.
- The googlefonts profile cannot run here (missing `glyphsets`); its name/fvar/STAT checks are unseen.

## 2. Principles

1. Imported trees stay immutable; all changes go into a new working revision `v0460_w2` copied from w1, one concern per commit.
2. FontBakery always runs **unconfigured**, statics and VF separately. Waivers are signed human decisions in the database, bound to check, message code, glyph list where relevant, tool version and artifact hash.
3. Design-contract items (glyphs, geometry, space behavior, family name) change only with explicit owner approval.
4. Every change is proved to touch only intended tables **and** nothing else: compared by glyph name for outlines, advances, kerning pairs and gvar tuples, not by byte diff.

## 3. Group A: mechanical metadata (recommend; owner approves the group)

| # | Finding | Change | Notes |
|---|---|---|---|
| A1 | `no_mac_entries` | `setupNameTable(..., mac=False)` **and** strip every platform-1 name record in a final step in both scripts | `mac=False` alone leaves 12 Mac records in the VF **(V)**. |
| A2 | `win_ascent_and_descent` | Set OS/2 **version 4**, fsSelection bit 7, usWinDescent **327** in all six files; leave hhea and typo at 1200/-200/0 | Modern Windows apps, Word and browsers then use typo (1400). Legacy GDI consumers read win and get 1527 (+126, about 9% looser): accepted divergence, to be documented. Prototype passes OTS and the check **(V)**. |
| A3 | `smart_dropout` | Add `prep` (`B801FF85B0048D`), `gasp` **version 1** `{0xFFFF: 0x000F}`, `maxp.maxStackElements >= 2` | Prototype: OTS accepts; check passes; FreeType renders 9 sizes (8-48 ppem) pixel-identical, static and VF **(V)**. Windows/macOS behavior I: low risk. |
| A4 | `stylisticset_description` | `featureNames { name "..."; };` inside ss01-ss05 in the feature code | Works only because all tables are built; shifts VF name IDs (axes 256/257 to 261/262) so the diff shows name, fvar, STAT changes. `hb-shape` output identical **(V)**. Wording must say what each set converts (ss01 diamond to feather; ss02 feather to circle; ss03 to double; ss04 to minimal; ss05 to diamond). |
| A5 | VF vs static naming | Use the statics' order: STAT ORNM ordering 0, wght 1; instances "Regular", "Bold", "Ornamented", "Ornamented Bold"; PS names `...-OrnamentedBold`; add STAT Format 3 with linkedValue 700 on Regular | Renames instances and PS names, so owner confirms. |

## 4. Group B: decisions for the owner

| # | Finding | Options | Recommendation |
|---|---|---|---|
| B1 | `.notdef` blank | Hollow rectangle, advance 1680 (matches the letter cell), sidebearings >=100, vertical extent about -300..1000, stroke 60-80 (clearly heavier than the 42-unit stemline); VF masters point-compatible with a heavier Bold stroke | Adopt. New glyph = owner approval. Apply last, with B7. |
| B2 | Name length | (a) shorten the family to <=26 chars (Bold) or <=15 (Bold Ornamented); (b) keep the family, set Ornamented statics ID1 "Modern Compact Shield Ogham Orn" (31, passes), ID16/17 carry the full names, and record signed waivers for the VF check and the Microsoft instance-name checks; (c) waive everything | (b), unless you want to rename the family. **Do not mark STAT entries elidable.** The family name is in the frozen contract, so (a) is yours to call. |
| B3 | `space` ink at U+0020/U+00A0 | (a) keep per contract, waiver; (b) empty U+0020/U+00A0 and ink only on U+1680: needs a new glyph, cmap and GSUB changes and breaks the README contract; (c) empty spaces plus GSUB swap: shaper-dependent (terminals, some PDF/canvas paths show a broken stemline) | (a). Document that justification, `word-spacing` or `letter-spacing` widen the advance and leave a gap in the stemline. |
| B4 | `code_pages` | (a) leave 0, waiver; (b) set Latin-1 | (a): a bit would over-claim for a font mapping only A-Z. |
| B5 | `contour_count` | Waiver bound to the exact flagged glyph list and font hash (not a blanket per-message waiver) | Adopt. Statics only. |
| B6 | `avar` | (a) waive (stem linear within about 1 unit); (b) identity avar (harmless, passes OTS) | (a). |
| B7 | `unreachable_glyphs` = `break` | (a) remove, own commit; (b) keep; (c) expose as a stemless-space feature | Ask what it was for. Removal is verified safe (outlines, advances, gvar and `hb-shape` identical by name), though glyph IDs shift and OS/2 xAvgCharWidth changes. |
| B8 | Smaller OS/2 and name items | sxHeight 0; vendor ID `????` (needs your approval); name ID 3 form `0.460;VEND;PSName`; WWS bit and IDs 21/22 for the Ornamented faces | Choose a vendor ID when you're ready; the others are low priority. |

## 5. Order and gates

1. Copy w1 to `v0460_w2`. Apply A1 to A5 as separate commits. After each: rebuild in scratch (`TZ=UTC SOURCE_DATE_EPOCH=0`); compare old vs new **by glyph name** (outlines, advances, kerning pairs, gvar tuples), expecting identical; table diff showing only the intended tables (`head` checkSumAdjustment is expected noise); the eight legacy scripts; `ots-sanitize` on all six files including the TTC; FontBakery universal, opentype, microsoft and adobefonts **unconfigured**, statics as one family and the VF separately; `hb-shape` over every cmap code point and every kerning pair at ss01-ss05, ORNM 0/0.49/0.5/1, wght 400/550/700, old vs new; FreeType renders at several sizes.
2. After owner decisions, apply B1 to B8 the same way. B1 and B7 go last, each as its own commit, because both shift glyph IDs and xAvgCharWidth.
3. Add a static-vs-VF tolerance test (advance, bounds, stem height, ink area); proof renders of the 97-contour circle glyphs in the VF.
4. Record everything in the evidence database; record each waiver as a human decision with the exact binary hash.
5. Gate: no FAIL or ERROR without a recorded decision; every WARN reviewed; no unintended changes.

## 6. Out of scope

**Owner decision, 2026-12-05:** macOS and Windows testing (and other platforms and applications) is community-reported through GitHub issues (`.github/ISSUE_TEMPLATE/platform-report.yml`) and is not a release gate; the README lists what was and was not tested. Still out of scope here: CoreText FeatureVariations support, Word's inability to set custom axes, GDI behavior, physical proof and release.

**Owner decision, 2026-12-05:** an independent historical review is not planned. It is not a release gate. The font makes no claim of historical accuracy; the README says so, and the dashboard shows the gate as "not planned". Microsoft Font Validator and `ftxvalidator` wait for that platform testing. This plan does not make the font release-ready.
