# F. Tabletop / product / macro / miniature cinematography (working note)

Date 2026-11-17. Search depth: ~8 web searches (summaries only; primary texts not all opened). Tags: [experiment] [practitioner] [rule-of-thumb] [inference]. Numbers in the final section are [inference] unless stated; test them in renders.

## 1. Tabletop / product setups

- [practitioner] Small/detailed products (jewelry, cosmetics) are shot with 90-100 mm macro (full-frame equiv.); video guides cite 85-100 mm primes for sharpness and compression. Back up and zoom in rather than get close and go wide (less distortion). Longer lenses (180-200 mm) let the operator stay out of the lights. (format.com, photographytalk, digital-photography-school; URLs below)
- [practitioner] Seamless sweep (paper/vinyl) = curved transition from backdrop to tabletop, removes the horizon line behind the product. Background lit by its own lights aimed across the sweep; stop brightening when it flares/wraps the product or lowers contrast. Gradient = light falloff on the sweep.
- [practitioner] Probe lenses (Laowa 24 mm 2x Macro Probe f/14; Pro2be T8 with direct, 35-degree and 90-degree periscope heads) give low-angle / high-angle views without tilting the body, very small working distance; 24 mm wide + close = strong perspective, "bug's-eye" feel. Mostly useful for 1 cm gem presentation. (lensrentals, petapixel, digitalcameraworld)
- [practitioner] Motion control rigs are used for repeatable tabletop moves; not found in searches beyond generic mention. [no source verified]
- Fill fraction: no authoritative number found. [rule-of-thumb] product ads commonly show the hero at 50-70% of frame width with negative space reserved for text; vertical-video guides reserve lower third for captions and keep key content in the middle ~60% (cliprise, invideo).

## 2. Scale cues

- [practitioner] Miniatures read as large via: high frame rate (rule: shoot at ~sqrt(scale denominator) x 24 fps, a looser one: denominator x 24, e.g. 1:10 -> ~240 fps; ASC Frankenstein report says the rule only gets "in the ballpark", water/fire need tests; 75-125 fps for water), deep focus (small aperture, lots of light), wide lens close to the model, atmospheric haze/smoke, detail. Telephoto compresses space and breaks the illusion. Water droplets/surface tension do not scale. (nofilmschool, modelshipsinthecinema, maacindia, ASC, broadcastbeat)
- [inference] Dropping a body of size s in real time at "boulder" scale looks wrong because fall/roll time scales with sqrt(length): a 2 m object vs a 20 cm object, ratio 10 -> slow down time by ~sqrt(10)=3.2x for giant look; 1 cm gem vs 20 cm: speed up ~sqrt(20)=4.5x. (physics scaling; Froude similarity, standard)
- [experiment] Held, Cooper, O'Brien, Banks 2010 (ACM TOG 29(2)) "Using blur to affect perceived distance and size": a probabilistic model of defocus blur as absolute-distance cue; viewers' distance/size estimates matched the model; adding geometrically correct blur (not simple approximations) makes scenes look small (tilt-shift) and, inversely, removing blur or reducing it makes scenes look farther/larger. https://escholarship.org/uc/item/3ts0x35k . (Note: your query's author list was wrong; Basri/Agrawala/Hanrahan are not authors.)
- [inference] Inverse for us: keep DOF deep (focus-throughout, f/11+ look) when we want "boulder"; allow shallow DOF with creamy falloff for "gem/jewel" macro feel. Mixed: floor far end sharp = large.
- [experiment] Horizon ratio (Sedgwick 1973): if the horizon is at eye/camera height, an object extending 2/3 above and 1/3 below the horizon is 3x eye height; supports relative size in pictures, even with an implicit horizon (Rogers). Bingham: doubling simulated eye height did not halve size judgments as the hypothesis predicts, so it is a weak, not decisive cue. Texture gradient alone does not specify distance/size (Eriksson); but texture element scale versus object helps relative size. https://pmc.ncbi.nlm.nih.gov/articles/PMC2929966 , https://link.springer.com/content/pdf/10.3758/BF03211771.pdf
- [inference] Floor grid: grid cell is a ruler. Make cell = round real unit at the story scale (e.g. 1 cm for gem, 10 cm for table object, 1 m for boulder) and keep the cell count across the object consistent; liked grid floor is therefore also a scale cue. Add fine grain (sub-cell texture) for large scale: real ground has detail at multiple scales; a smooth floor reads as small/toy.
- [practitioner] Reference objects (hand, coin, pebbles, grass) set scale instantly; for boulder, add small stones/ gravel/ people-silhouette; for gem, a fingertip or sand grains.

## 3. Showing 3D shape

- [experiment] Palmer, Rosch & Chase 1981 (Attention & Performance IX): canonical perspective: preferred views rated best, imagined, photographed, and named fastest; typical view is above and offset, i.e. a three-quarter view showing the most surface with least self-occlusion; later work: both object properties and experience contribute (Blanz 1999; Konkle & Oliva 2011), conflicting results for novel objects. https://pmc.ncbi.nlm.nih.gov/articles/PMC3408867 , https://core.ac.uk/download/210949379.pdf
- [inference] Our bodies are novel (gomboc-like), so canonical-view findings apply loosely; the safe rule is to avoid accidental views (looking down the symmetry axis, edge-on to a flat face) where facets merge, and keep elevation at ~25-40 degrees so top and side faces both show. The rolling body passes through accidental views anyway; elevation helps because there is always a visible top.
- [experiment] Shape from shading: the light-from-above prior is weak and easily overridden by small lighting cues; shape errors minimal with light about 20-30 degrees above the viewing direction (PMC4006223; PMC5298568). Cast shadows are read under the same assumption (shadow below object).
- [practitioner/inference] Key light from above-side (45 deg to camera axis, elevated), soft; fill low; a rim/kicker light behind separates the silhouette from the background and gives edge on glaze/brass; for glass/gems use dark-field vs bright-field edges and a gradient backdrop so edges read. Avoid pure flat frontal light (shape disappears). Previous feedback (dark disliked, pale/low contrast hard) argues for a mid-tone background with the subject both lighter and darker patches: contrast at silhouette edges, not overall exposure.

## 4. Motion on a floor

- [inference] Side-on (camera at floor level, horizontal) shows rocking angle and the contact point best (silhouette against the horizon), but loses the floor pattern/grid and makes the object dwarfed by foreground; reads as "big/monumental". 3/4 high (25-45 deg) keeps both the contact point and the grid visible, and the rolling axis/roll direction legible; top-down loses height and rocking angle (can't read tilt), good only for travelling paths. Low (5-15 deg) hero angle: big, heroic, contact point partly hidden by floor grazing; fine for boulder.
- [rule-of-thumb] Motion blur: 180 degree shutter (1/48 s at 24 fps; 1/60 at 30) is the film default; for real-time rolling use 0.5 frame blur; no blur reads as stuttery/CG, too much hides the contact point. For slow-motion-scaled giants, blur is proportional to playback time not sim time.
- [inference] Keep contact point visible: slight elevation, small contact shadow + AO under body, glossy floor reflection optional (a mirror floor doubles the object and shows contact precisely, but may read as sticker/float if the shadow is missing). Sticker feeling comes from missing contact shadow and flat lighting/no depth.

## 5. Negative space in 9:16

- [practitioner] Tall frames: vertical stacking of weight; horizon becomes distracting in 9:16 drama guides; keep core content in middle ~60% (safe zone against UI), reserve bottom for captions. (dev.to cartney; cliprise; invideo; vidu)
- [inference] Options for the upper half when subject is on a floor: (a) raised horizon / elevated camera so floor fills 70-85% of frame (floor grid recedes, no sky/wall, grid is the "background" and doubles as scale cue); (b) a seamless cyc: floor sweeping into a gradient wall, horizon ~35-45% from top, soft gradient fills top; (c) low angle with strong background (gradient/bokeh) filling top; (d) top-down: no horizon problem, but loses shape and rolling readability; (e) vertical stacking: put a second element (shadow/reflection, trail, small group) in upper area. Best fit with previous feedback (grid floor liked): option (a)/(b).

## Sources
- Held et al. 2010: https://escholarship.org/uc/item/3ts0x35k
- Palmer et al.; Konkle & Oliva: https://pmc.ncbi.nlm.nih.gov/articles/PMC3408867 ; https://core.ac.uk/download/210949379.pdf
- Miniature film: https://nofilmschool.com/how-to-shoot-miniatures ; https://www.modelshipsinthecinema.com/p/blog-page.html ; https://www.maacindia.com/blog/?p=516 ; https://theasc.com/articles/frankenstein-miniature-cinematography ; https://www.broadcastbeat.com/?p=171813
- Product: https://www.format.com/magazine/product-photography-setup ; https://www.photographytalk.com/tags/procyc ; https://digital-photography-school.com/equipment-tips-for-quick-and-efficient-studio-product-photography/
- Probe lens: https://petapixel.com/2023/08/15/laowa-24mm-t8-2x-pro2be-macro-lens-promises-creative-expression/ ; https://www.digitalcameraworld.com/news/laowa-probes-even-deeper-with-24mm-t8-2x-macro-pro2be-and-its-a-cine-lens
- Horizon ratio: https://pmc.ncbi.nlm.nih.gov/articles/PMC2929966
- Shape from shading: https://www.ncbi.nlm.nih.gov/pmc/articles/PMC4006223/ ; https://www.ncbi.nlm.nih.gov/pmc/articles/PMC5298568/
- Vertical video: https://dev.to/cartney/vertical-video-composition-for-drama-the-2026-guide-567l ; https://www.cliprise.app/learn/guides/best-practices/aspect-ratios

## Implications for our renders (all [inference]; verify by test renders)

Common: floor grid with cell = round real unit; fine grain under grid; soft key 45 deg side + 25-35 deg above axis, rim light, fill so shadow side is not dark; mid-tone (not dark, not white) background; contact shadow + AO always; shutter 180 deg equivalent; no sticker marks.

1. Single hero body (4-40 cm): camera elevation 25-40 deg (3/4 high), 85-100 mm equiv. (FF), body fills 45-60% of frame WIDTH at rest (owner says small: lean 60%; allow 70% when rocking is small), body centre at 55-62% from top (lower than centre, rolling room below); floor fills lower 2/3, a seamless gradient/cyc or raised-horizon grid fills the top. Horizon (if visible) at 30-40% from top, soft. Follow-camera slow track so rolling path stays in frame; DOF moderate (f/5.6-8 equiv.) with floor far end softly falling off.
2. Small group (3-7 bodies): elevation 35-50 deg, 50-70 mm equiv., group bounding box fills 70-80% of width; horizon out of frame (grid only) or at 25% from top; keep contact points visible by avoiding overlap; deeper DOF so all are sharp.
3. Scale-up (boulder, 2 m): camera low 5-15 deg, 24-35 mm equiv. wide, close, deep focus (f/11-16), body fills 60-80% of frame height; horizon at 40-50% from top visible with hazy distant background; coarse + fine ground texture and small stones as reference; slow time by ~3x (sqrt of length ratio vs 20 cm) i.e. render at 2-3x frame rate or slow-mo playback; heavier, longer motion blur; dust/debris on contact.
4. Scale-down (1 cm gem): macro look, 100 mm macro or probe-like wide 24 mm close; elevation 15-30 deg; shallow DOF (f/2.8-4 equiv.) with focus on contact/facet, background bokeh gradient filling the top; body fills 60-75% of width; tiny grain/sand or fingertip as reference; grid cell 1 mm-1 cm; speed up motion ~4x vs 20 cm; add sparkle/rim lights and a gradient backdrop so glass/gem edges read.
Test matrix suggestion: elevation {15, 30, 45, 60} x fill {45, 60, 75}% width x floor-vs-cyc, judge by owner ratings on "small", "contact visible", "sticker".

Odd: the first Held query's author list (Basri, Agrawala, Hanrahan) was wrong; correct authors are Held, Cooper, O'Brien, Banks. Searches returned secondary summaries; fill numbers are mostly my inference, not sourced.
