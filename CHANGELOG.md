# Changelog

## 1.1.0 — 2026-12-27

- Every diagonal now ends in a level cut, on the baseline and at the cap height.
  W, X and Y were short of the cap height; K, the leg of R, the tail of Q and 7
  ended in slanted cuts that floated or overshot.
- Redrew S from two round bowls. It was built on the same five bars as 5 and
  read as a 5 at small sizes. 5 keeps its square upper turns.
- Redrew 2, 3, 5, 6 and 9 as single strokes with round turns and square ends,
  removing the bumps and notches where rounded bars overlapped. 9 is 6 turned
  half way round.
- Gave A's strokes the weight of the other letters (they were heavier and
  tapered) and its crossbar the full stroke weight. V's strokes no longer taper.
- Rebuilt K, M, N, X, Y, Z, 1, 4 and 7 from the same level-cut strokes, removing
  the slivers at their joins.
- All figures share one advance width, so columns of figures align.
- The dollar sign is an S with a stroke (it was a C). The ampersand is the "et"
  form. Braces point outward. The question mark matches the new figures.
- Side bearings are measured per glyph: round, slanted and open sides get less
  than a straight stem. Every letter used to have the same bearing.
- Kerning is measured for every pair with a slanted or overhanging side, and
  for those letters beside common punctuation: 435 pairs, by group, so accented
  letters kern as their base letter does. The nine hand-set pairs, which spaced
  only the words ORRAE LABS, are gone.
- The registered sign's R had its leg outside the ring; it is drawn to fit.
- Outlines are stored in whole units, so the source builds identically on
  every platform.

## 1.0.0 — 2026-08-27

- Relicensed the complete family under the SIL Open Font License 1.1.
- Added editable UFO source and reproducible Fontmake builds.
- Expanded coverage to the Google Fonts Latin Core character set.
- Added combining-mark positioning and platform-compatible OpenType metadata.
- Added Google Fonts FontBakery validation and npm/CDN package metadata.

## 0.2.0 — 2026-08-26

- Adopted the Orrae Sans family name.
- Established the initial O, R, A, E, L, B, and S geometry.
- Extended the system across A–Z, numerals, and essential punctuation.
- Added custom kerning and the `ss01` alternate A.
- Added deterministic TTF, OTF, and WOFF2 generation.
