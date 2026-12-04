# D. Staging many subjects in one fixed 9:16 frame

Tags: [experiment] = measured in a paper; [rule-of-thumb] = craft/textbook practice; [inference] = my extrapolation to our case.
Caveat: searches returned abstracts/secondary pages. Katz and Block were NOT read directly (claims about them come from secondary summaries). Bordwell book text not read; blog snippets only.

## 1. Depth vs across

- Bordwell (Figures Traced in Light, 2005) frames staging as arranging actors within the frame; he distinguishes depth staging from deep-focus cinematography (they are separate techniques). Planimetric = figures on planes parallel to the background (term from Wolfflin, via secondary source). [rule-of-thumb]
- Bordwell on Hou Hsiao-hsien: telephoto compresses space so figures in rows perpendicular to the camera read like a "clothesline"; compression tends to equalize everything. [rule-of-thumb] -> a telephoto row stacks subjects at near-equal size, which is exactly what we want for many equal bodies, but removes hierarchy.
- Bordwell on 1940s depth staging: big foreground figures take frame area and limit room for depth arrangement. [rule-of-thumb] -> a hero-front layout costs frame space; keep the foreground plane at medium-shot distance or farther.
- Bordwell/Barr "gradation of emphasis": staging ranks which elements matter; deep staging multiplies points of interest in one shot without cutting. [rule-of-thumb]
- Block, The Visual Story (ch. 3 Space): four spaces: deep, flat, limited, ambiguous. Convergence is the strongest depth cue, size change second. [rule-of-thumb, secondary source] -> to get depth read from a rendered scene use a ground grid/texture converging, and size gradient; don't rely on shading alone.
- Depth helps tracking: Haladjian et al. found segregating targets and nontargets in depth removes nontarget inhibition, and distributing targets across two depth planes increased tracking capacity (stereoscopic displays). [experiment; stereo, not monocular pictorial depth -> transfer to a flat video is [inference]]
- Deliberate occlusion: Scholl & Pylyshyn 1999: tracking survives brief occlusion (mechanisms allow for it). [experiment] -> brief, predictable occlusion by a larger/nearer body is tolerable; long or ambiguous occlusion at the moment of a stop is not, given the rule that each stop is a sound event.
- Diagonal in depth: a row going diagonally in depth (near-left to far-right) uses the tall axis of 9:16 and gives each subject a distinct screen position with no overlap, while perspective scales them. [inference; consistent with Block's convergence/size cues]

## 2. Groups, pattern, odd-one-out, how many to follow

- Multiple object tracking: classic ~4 targets (Pylyshyn FINST). Alvarez & Franconeri 2007: capacity is not fixed; with slow speeds and objects kept far apart up to 6-8, at fast speeds only 1. Capacity is set by a flexible resource tied to spatial resolution of attention. [experiment]
- Franconeri et al. 2010: object spacing (crowding) may be the root cause of all MOT limits. [experiment; contested vs resource account]
  -> Implication: the real fear is proximity, not count. Bigger bodies in a tighter frame raise crowding only if gaps between bodies shrink in screen space. Keep screen gaps >= roughly a body diameter at the time of stops. [inference]
- Grouping and MOT: grouping targets with each other helps tracking; grouping targets with distractors hurts; common-fate (coherent motion) helps; similarity grouping (colour/shape) among targets helps; contour interpolation/connectedness can bind targets to distractors and hurt. [experiment, multiple studies via search summaries, not full-text checked]
  -> Identical bodies in a regular layout form one Gestalt group (good for "this is a crowd"), but moving bodies that pass near the odd one get grouped with it. [inference]
- Pop-out: Treisman feature integration; Wolfe Guided Search: a single feature-different item is found in near-constant time regardless of distractor count; conjunction search is slower; the singleton must differ in one salient feature (colour, orientation, motion, size) from a homogeneous field. [experiment]
  -> "One different among many" works best when the crowd is homogeneous and still/regular, and the odd one differs in one feature. Motion onset/difference is itself a strong pop-out cue. [inference] Heterogeneous crowd kills pop-out. Frame the odd one by: placement at an isolated spot (space around it), the only coloured/shape-different one, and not at the edge where crop competes.
- Grid vs organic: grid = readable count/regularity, strong symmetry, easy to see which cell is different; organic cluster = natural, but occlusion and crowding unpredictable. [rule-of-thumb] For 80+ bodies, treat the crowd as a texture (ensemble), only 1-4 are prominent at once. [inference from MOT limits]

## 3. Comparison layouts

- Gleicher et al. 2011 (Information Visualization 10(4)): all comparison designs are built from juxtaposition (separate positions, or temporal), superposition (overlay in shared space), explicit encoding (draw the difference). [taxonomy]
- L'Yi et al. 2021 (Comparative Layouts Revisited, 127 papers): the common belief that superposition is best for small differences is not uniformly supported; juxtaposition can work. [review]
- Mapped to video [inference]:
  - Juxtaposition spatial = bodies side by side (our current). Costs size, splits attention, but each body keeps an unobstructed read.
  - Juxtaposition temporal = one after another in the same spot (no cuts needed if bodies enter in turn). Max size, but memory load and viewer must wait; clashes with "10-20 s".
  - Superposition = same lane/same start, overlaid trajectories or ghost trails; compares paths directly but overlap is the thing we forbid; only OK with trails as thin lines, not bodies.
  - Explicit encoding = a drawn difference (e.g. a marker line at stop position); owner rule: no overlays/gimmicks by default, so use the ground itself (a line on the floor all bodies cross) as the shared reference. Shared ground reference makes juxtaposition comparable. [inference]
- Common start line and common finish reference make side-by-side comparison readable (racing/track convention). [rule-of-thumb]

## 4. Hero + crowd, telephoto stacking

- Hero in foreground, crowd behind: the near plane is large by perspective, crowd keeps context. Rack focus/DoF change is available only if render supports it; with no cuts, a fixed shallow DoF can pre-rank hero (sharp) vs crowd (soft). [rule-of-thumb] Risk: soft crowd bodies stop sounds with no visible stop; blur hides the very event we need. Prefer sharp everywhere and let perspective rank. [inference]
- Telephoto (long focal length, camera far away): compresses depth, so a deep row has little size falloff; fits many equal subjects, reduces parallax, keeps camera far but with a narrow FOV so bodies are large on screen. This is the opposite of "pull back": move camera away AND zoom in (narrow FOV). In a render this is free. [rule-of-thumb + inference]
  - NB: 9:16 is narrow horizontally; a row in depth (along the tall axis) fits more bodies at the same screen size than a row across. Depth column is the natural 9:16 layout. [inference]
- Product line-up photography: items in a staggered/diagonal row or stepped risers so each is visible; tilting camera down onto a surface avoids overlaps. Domino/marble-run framing: camera follows or sits at the end of the chain; subject path leads along a diagonal into the frame. [rule-of-thumb; no source fetched]
- High camera angle: looking down at a plane separates bodies in screen space (no occlusion), at the cost of depth cues; low angle gives hero feeling but causes overlap. [rule-of-thumb]

## 5. Travel paths

- Frame for the end state, not the whole path, when stops are the events: the settled arrangement should be the best composed frame; viewers' attention goes to the stop. [inference from owner rule: stop = sound event]
- If a body travels far, let it enter from the near edge or from a visible source (a ramp, slope, the top of frame) so appearance is motivated; exit only by stopping, never by leaving. [inference from owner rule]
- Motion toward the camera along the ground diagonal grows the body and ends large: the climax is near, large, and low in frame. Motion away shrinks it exactly when it stops: avoid. [inference]
- Plan stop positions (clustering the final resting zone near the frame's upper third / optical centre) and let the camera frame that zone, rather than the swept area. Bodies that start outside the frame are acceptable if they roll in under visible motion. [inference]
- Tracking-camera is excluded (fixed camera), so reduce path length in screen space instead: shorter run-out, lanes aligned to depth axis (travel in/out of the screen wastes less width than lateral travel in 9:16). [inference]

## Answer to the owner's question (inference)
Pulling back is driven by path extent, not only overlap. Overlap is avoidable by layout (depth column, staggered diagonal), and MOT evidence says crowding/proximity, not count, is what hurts. A narrower FOV from farther away plus lanes along the depth axis lets bodies be larger at no overlap risk.

## Staging patterns

1. Depth column (telephoto). Intent: compare 4-12 equal bodies fairly. Large because: lanes run along the tall axis, long lens keeps similar sizes, one body per lane. Risks: far ones small, near ones occlude if lane spacing < body width; flat read. Evidence: rule-of-thumb + inference.
2. Staggered diagonal line in depth. Intent: show order/sequence of stops. Large: diagonal uses frame height, perspective gives hero-ish front body. Risks: front body dominates unintentionally; far end tiny. Evidence: Block depth cues (secondary), inference.
3. Hero-front, crowd-behind. Intent: story about one body among many. Large: hero near camera at medium-shot distance, crowd as textured band behind. Risks: foreground costs frame area (Bordwell), crowd bodies' stops hard to see; blur hides sound events. Evidence: rule-of-thumb.
4. Odd-one-out in a homogeneous grid. Intent: sell "one different among many". Large: grid compact (telephoto, high angle); odd one has isolated space. Risks: moving neighbours group with it (MOT interference); heterogeneous crowd kills pop-out. Evidence: experiment (Treisman, Wolfe; MOT grouping).
5. Ring seen from elevated angle. Intent: symmetric many-body event, all equally important, radial motion toward centre or outward. Large: ring fills the frame width; elevated view prevents occlusion. Risks: back-of-ring bodies small; only 4-8 trackable at once if moving fast. Evidence: inference.
6. Staggered grid on a tilted floor (risers). Intent: 20-80+ bodies as an ensemble; 1-4 highlighted by timing. Large: rows offset by half a pitch so each sees gaps; camera high. Risks: crowding when gaps shrink (Franconeri 2010); readable only as texture. Evidence: experiment (spacing) + inference.
7. Sequential lane (temporal juxtaposition, same spot). Intent: comparison needing max size (2-4 bodies, one after another). Large: single body fills the frame. Risks: memory load, longer, bodies waiting off-frame must be motivated. Evidence: Gleicher taxonomy (temporal juxtaposition) + inference.
8. Shared start line + shared reference line. Intent: fair comparison of distance/stop. Large: lateral layout but narrow lanes; ground line aids reading differences without overlays. Risks: width-limited in 9:16, so small. Evidence: rule-of-thumb.
9. Two-depth-plane split (near row / far row). Intent: 8-12 bodies where one row would be tiny. Large: two rows of 4-6 instead of one of 12. Risks: far row occluded by near row if camera low; row spacing must clear body height. Evidence: experiment for depth segregation aiding tracking (stereo), inference for pictorial.
10. Converging-ramp entry. Intent: motivated entrance for far-travelling bodies, climax near camera. Large: body grows as it comes; stop is the best-composed frame. Risks: bodies converge and cluster at the end, so overlap; needs final slots pre-planned. Evidence: inference.

## Sources
- Alvarez & Franconeri 2007, How many objects can you track: https://visualcognition.psych.northwestern.edu/publications/AlvarezTracking2007.pdf
- Franconeri et al. 2010 Psych Sci (spacing account): https://visualcognition.psych.northwestern.edu/publications/FranconeriPsychSci2010.pdf
- Pylyshyn visual indexing: https://en.wikipedia.org/wiki/Visual_indexing_theory
- Haladjian et al. depth segregation in MOT: https://researchers.westernsydney.edu.au/en/publications/segregating-targets-and-nontargets-in-depth-eliminates-inhibition/
- Gleicher et al. 2011 / follow-up: https://pages.graphics.cs.wisc.edu/VisSnacks/papers/comparison ; https://arxiv.org/pdf/2009.00192
- Wolfe Guided Search 6: https://pmc.ncbi.nlm.nih.gov/articles/PMC8965574 ; Wolfe & Utochkin: https://pmc.ncbi.nlm.nih.gov/articles/PMC6513732
- Bordwell Figures Traced in Light: https://davidbordwell.net/books/figures_intro.php ; blog staging: https://davidbordwell.net/blog/category/technique-staging ; gradation of emphasis: https://davidbordwell.net/blog/2008/11/13/gradation-of-emphasis-starring-glenn-ford/
- Block, The Visual Story ch.3 (secondary): https://www.oreilly.com/library/view/the-visual-story/9781317745693/xhtml/Ch03.xhtml
- Grouping in MOT (search summaries): https://www.biorxiv.org/content/10.1101/758573v1.full.pdf ; https://repub.eur.nl/pub/105552/REPUB_105552-OA.pdf
- Not found/not read: Katz, Shot by Shot (no source read); Bordwell On the History of Film Style.
