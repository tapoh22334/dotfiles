# Optics and conversions

**Say which convention a focal length uses.** Blender with `sensor_fit = HORIZONTAL` and a 36 mm sensor fits the 36 mm to the frame *width*. A full-frame camera held in portrait has 24 mm across the width, so full-frame-portrait equivalent = 2/3 × (36-mm-on-width lens). Quote distances in subject widths; that is convention-free.

**Field of view (36 mm on width, 9:16):** horizontal FOV = 2·atan(18 / f); vertical half-FOV = atan(32 / f).

**Lens from size target:** a subject of width D (m) at distance d (m) covers fraction s of the frame width when
`f = 36 · s · d / D` (36-mm-on-width). Example: s = 0.50, d = 5 D → f = 90.

**Perspective is set by position, not lens.** Near/far size ratio of two subjects = far distance / near distance. Same framing from twice as far with twice the lens: less size change in depth, flatter, more equal (good for comparison; weaker sense of approach).

**Horizon in frame** when elevation < atan(32 / f): about 33° at f = 50, 20° at f = 90, 13° at f = 135. Below that the top of the frame shows background: design it (mid-tone, not dark).

**Camera height** = look-at height + distance · sin(elevation). Express it in subject heights: below 0.5 body heights reads as "large/at its level"; looking down 40°+ reads as "on a table/small".

**Depth of field** (thin lens): hyperfocal H ≈ f² / (N·c); near/far limits ≈ s·H/(H ± s). For "deep", put every stopping subject between the limits; for "small and precious", shallow but still containing every stop. Blur consistent with depth reads as miniature (Held et al. 2010); blur inconsistent with depth reads as fake.

**Phone visual angle:** a phone ≈ 7 cm wide viewed at ≈ 35 cm subtends ≈ 11.4° across. A subject at fraction s of the width ≈ 11.4° × s (31% ≈ 3.6°; 50% ≈ 5.7°; 70% ≈ 8°, about what 31% gives on a 55" TV at 2.5 m). Phone viewing distance: mean 36.8 ± 6.6 cm (Bababekova et al. 2011).

**Edge stretch:** below about 28 mm (36-mm-on-width) round subjects near the frame edges stretch visibly; keep stopping subjects off the outer 10% at short lenses.
