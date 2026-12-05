# Modern Compact Shield Ogham 0.460

First release, from **Fimbul Foundry**. A contemporary geometric Shield Ogham: nested arches and chevrons above a continuous stemline, with optional ornamental dots, five terminal styles and ornamental separators. Maps U+1681–U+1694, U+169B–U+169C and Latin keys.

*A modern interpretation. It has not been independently reviewed against the manuscript and makes no claim of historical accuracy.*

## Files

- **Static:** `-Regular`, `-Bold`, `-OrnamentedRegular`, `-OrnamentedBold` (`.ttf`)
- **Collection:** `ModernCompactShieldOgham.ttc` (the four statics)
- **Variable:** `ModernCompactShieldOgham-VF.ttf` (`wght` 400–700, `ORNM` 0–1)
- `OFL.txt`, `SHA256SUMS`, `manifest.json`

Install one set only; all share the family name. Check files with `sha256sum -c SHA256SUMS`. On Linux, copy to `~/.local/share/fonts/` and run `fc-cache -f`.

## Known limits

- `ORNM` needs FeatureVariations support. LibreOffice ignores it; use the static Ornamented faces there.
- Justification and letter or word spacing open gaps in the stemline.
- Latin `x`, `X`, `:` and `;` are separators, not letters.
- Strokes are faint below about 16 px.

## Testing

Tested on Fedora Linux: OTS, FontBakery 1.1.0 (four profiles), HarfBuzz and FreeType rendering, Firefox, LibreOffice. FontBakery is not clean: 47 FAIL and 14 WARN, each recorded with a reason as an owner waiver.

Not tested: macOS, Windows, Safari, Chrome, Edge, Office, Adobe apps. Reports are welcome as GitHub issues.

Vendor ID `FMBL`: registration requested from Microsoft, not yet confirmed.

## License

Fonts: SIL OFL 1.1, © 2026 Theron Conrey, Reserved Font Name "Modern Compact Shield Ogham". Build software: GPL-3.0-or-later.

## Verify

Checksums are in `SHA256SUMS`. Source: `source/working/shield_ogham_v0460_w4`, commit `cd9eb94`. Manifest `b4f7c772299e90d8a9c1ba30f001e14df6630de279e7f3d2a4ef21428837f7c9`.
