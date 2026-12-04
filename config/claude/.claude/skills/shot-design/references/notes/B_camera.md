# B. Camera grammar for small-object rolling videos (9:16, fixed camera, no cuts)

Tags: [experiment] = peer-reviewed empirical result; [rule-of-thumb] = craft/textbook/practitioner;
[inference] = my derivation for this project (geometry or reasoning, not tested on our footage).
Verification note: items marked (V) were read this session (abstract/summary level, via search/fetch).
Items marked (R) are recalled from memory and NOT re-checked; verify before citing externally.
Full-text effect sizes were not retrieved for any paper.

## 0. Bottom line (what to change in the fitter)

1. Size the frame for the climax, not the trajectory. Today: "longest lens that keeps whole trajectory in frame" => subject small. [inference]
2. Perspective (what the picture "feels like") depends on camera position; focal length only sets crop. Choose position (height, distance) from intent first, then lens to frame. [rule-of-thumb, optics]
3. Scale impression is mostly controlled by 4 things: camera height relative to body, depth of field, background/texture-gradient scale, and motion timing. [experiment for DOF (Held 2010); rule-of-thumb for the rest]
4. Low angle is the best-supported "bigger / more powerful" lever, but effects on judgments are modest and context dependent. [experiment, mixed]

## 1. Angle and height

- Kraft (1987) "The influence of camera angle on comprehension and retention of pictorial events", Memory & Cognition 15:291-307, doi:10.3758/BF03197032 (V, abstract-level). Slide stories, low/eye/high angle. Angle affected character ratings and memory in line with aesthetic principles: low = strength/superiority, eye level = parity, high = weakness/insignificance. Memory for the angle itself was poor (viewers keep the story, not the angle). [experiment] Subjects were people, not objects.
- Meyers-Levy & Peracchio (1992) "Getting an angle in advertising: The effect of camera angle on product evaluations", J. Marketing Research 29:454-461 (V via secondary sources). Products shot from a low angle were evaluated more favorably than from high angle or eye level; explanation: learned height=superiority heuristic. A later replication reportedly failed on the need-for-cognition moderation (Univ. Twente thesis, secondary). [experiment, partly unreplicated] This is the closest evidence for OBJECTS.
- Baranowski & Hecht (2018) "Effect of camera angle on perception of trust and attractiveness", Empirical Studies of the Arts, doi:10.1177/0276237417710762, PDF https://experimental.psychologie.uni-mainz.de/files/2024/06/2018BaranowskiHecht_Camera_Angle.pdf (V). Actually about trust/attractiveness, not dominance. Personality ratings were not simply altered by angle; context matters; both high and low angles sometimes lowered trust. [experiment] => do not over-rely on "low = power" as a universal law. Correction to the brief: B&H is not a power/dominance study.
- Webcam camera-height work (via search summary, V weak): people filmed from a low camera were judged taller than from a high camera. Supports "low camera => subject looks bigger". [experiment, secondary; authors not captured]
- Mandell & Shaw (1973) "Judging people in the news -- unconsciously: effect of camera angle and bodily activity", J. Broadcasting 17 (R). Reported angle effects on credibility. [experiment, not checked]
- Film practice: Mascelli "The Five C's of Cinematography" (1965): low angle = dominance, heroic, tall; high angle = diminishes, subordinates; eye level = neutral. Brown "Cinematography: Theory and Practice" (3rd ed. 2016) and Mercado "The Filmmaker's Eye" (2010) say the same and add that angle is relative to the subject's own eye line. [rule-of-thumb]
- Dutch angle: conveys unease/disorientation in narrative; no solid experimental evidence retrieved. [rule-of-thumb] Poor fit for a rolling object whose stability is the story: tilting the horizon fights the gravity cue.
- Top-down / flat-lay: removes the horizon and depth cues, reads as graphic/diagrammatic, "map", clarity; strong for comparison and many bodies (no occlusion, uniform scale across frame). Also helps miniature look (see 2). [rule-of-thumb + inference]
- For tabletop objects, "own eye level" (camera height about 0.3-1x body height, near-horizontal) puts the horizon through the body, floor recedes steeply, the body is silhouetted against background: reads as a monument/landscape feature. [rule-of-thumb] Horizon-ratio as size cue: the horizon line cuts every object at camera-height/object-height, and eye-height-scaled judgments of size are measurable (Sedgwick 1973; Wraga & Proffitt 2000, both R). [experiment, not re-checked] Inference: a camera at ground level makes viewers read themselves as ground-level, i.e. the object is as big as what a person would see at that height -> bigger.
- Practical caveat for us [inference]: at near-ground height, bodies in the foreground occlude those behind it; with 80 bodies low angle hides most. Use low angle for 1-5 bodies, 25-45 deg or top-down for many.

## 2. Lens, distance, depth of field

- Optics fact [rule-of-thumb, textbook]: perspective (relative sizes, convergence, foreshortening) is set by camera-to-subject distance only. Focal length just crops. "Wide lens distortion" = being close; "long lens compression" = being far. Brown, Mercado.
- Wide + close: strong depth, near parts huge, rapid size change as an object moves toward/away -> energetic, intimate, immersive, "in the action". For a ball rolling toward camera it exaggerates approach (impact) but makes size inconsistent across a many-body scene. Risk: stretched edge shapes (for off-axis spherical-ish bodies at frame edge). [rule-of-thumb]
- Long + far: flat, stable size over travel, spatial relations easy to compare, observational/calm; objects look "pictorial/miniature-like" if also high. Good for comparison and for gömböc shape reading (less distortion of silhouette). [rule-of-thumb + inference]
- Depth of field as a scale cue: Held, Cooper, O'Brien & Banks (2010) "Using blur to affect perceived distance and size", ACM Trans. Graphics 29(2), doi:10.1145/1731047.1731057, https://escholarship.org/uc/item/3ts0x35k (V). Blur patterns consistent with a shallow DOF at close range make scenes look small (miniature); a quantitative model of blur-to-scale predicted human distance estimates well; the blur must correlate reasonably with other depth cues to work. [experiment] Related: Vishwanath & Blaser (2010) "Retinal blur and the perception of egocentric distance", J. Vision (R); Okatani & Deguchi (2007) (R).
  - Implication: shallow DOF => small/precious/"model". Deep focus => large/real/"landscape". [experiment + inference]
  - Tilt-shift look works best from a high viewpoint (blur band over a receding plane) because blur then correlates with depth. [rule-of-thumb, consistent with Held's correlation condition]
- DOF quantities [rule-of-thumb, optics]: DOF ~ 2*N*c*d^2/f^2 (d << hyperfocal). Example full-frame, f=100 mm, N=4, c=0.03 mm, d=0.5 m: ~ 1 cm - macro-like, whole body not in focus. At f=35 mm, N=8, d=1 m: ~ 0.4 m. In Blender, set f-stop with the sensor width matching the equivalent so blur scales correctly (check Camera sensor size).
- Macro look = very short distance + shallow DOF + shallow-angle light: reads "precious/small". [rule-of-thumb]
- Making a small object feel LARGE [rule-of-thumb; items 1-4 have experimental backing at the component level]:
  1. low camera, near-horizontal, horizon behind/through the body;
  2. deep focus (f/11-16 equiv.) so background is sharp and detailed;
  3. wide-ish lens (24-35 mm FF) close for foreground exaggeration, or long lens low to stack it against the horizon;
  4. coarse/small-grained floor texture (gravel, sand grains tiny relative to body) - familiar-size cues;
  5. motion: models are filmed overcranked by ~sqrt(scale factor) (standard miniature practice, Brown/ASC manual) so that falling and settling look massive. For a "boulder" (say 1:20) slow the sim/playback about 4x. [inference from standard model-photography rule; check whether real-time is a hard requirement]
  6. dust/debris/contact shadow and sound, outside camera scope.
- Making a small object feel PRECIOUS/SMALL: high angle (40-90 deg), shallow DOF, long lens (macro 85-135), soft isolated light, clean surface with fine texture gradients that is, a "jewel on velvet". [rule-of-thumb + Held]

## 3. Shot size

- Scale vocabulary [rule-of-thumb]: ECU (detail of the body), CU (body fills ~60-80% of frame width), MCU, MS (body ~20-30% of width, ground visible), WS (body <10%), EWS. Mercado ch. 1-2; Brown ch. on framing. Objects map by analog: CU on a stone = "face" of the object.
- Intensity: closer = more intense/intimate/emotional, wider = context, comparison, detachment. Common textbook claim; direct experimental support is for faces: Cutting & Armstrong (2016) "Facial expression, size, and clutter: Inferences from movie structure to emotion judgments and back", Attention, Perception & Psychophysics, doi:10.3758/s13414-015-1003-5, https://pmc.ncbi.nlm.nih.gov/articles/PMC4819543/ (V, press/abstract level). Expression read ~120 ms faster at ECU vs very far; clutter slows reading; filmmakers hold smaller faces longer. [experiment, faces only]. Inference: small subjects need longer to be read - our "too small" complaint is plausibly a real legibility cost, not only taste. [inference]
- Rooney & Bálint (2018) on shot scale and theory of mind; Benini et al. (2016) shot-scale and emotional involvement in films (R, not checked) - argue closer scales raise involvement.
- Shot-scale distributions: Salt, "Film Style and Technology" (1983/2009) and Cinemetrics (cinemetrics.uchicago.edu) normalise scale counts; Cutting, DeLong & Nothelfer (2010) "Attention and the evolution of Hollywood film", Psych. Science (V via search) show shot lengths ~lognormal and shortening over time; Cutting & Candan (2015) Projections (R). Not directly usable for choosing our frame; they say closer scales dominate dialogue-driven narrative and wide scales action (R). [observational]
- Short-form/mobile video: no primary-source data retrieved. Practitioner consensus (not evidence): subject fills 40-70% of frame width, centered in the safe zone (avoid top ~14% and bottom ~20% for UI). [rule-of-thumb, unverified]
- Our case [inference]: 9:16 has long vertical room; a body of width D should occupy 30-50% of frame width at the climax (MS-to-MCU), larger in CU variants. With many bodies, size the group's resting bounding box to ~80-90% width.

## 4. Camera movement vs fixed

- Heimann, Umiltà, Guerra, Gallese et al. (2019) "Embodying the camera: An EEG study on the effect of camera movements on film spectators' sensorimotor cortex activation", PLoS ONE 14(3):e0211026, doi:10.1371/journal.pone.0211026, https://pmc.ncbi.nlm.nih.gov/articles/PMC6415856 (V). 18 viewers, 3 s clips of an empty room: still, zoom, steadicam. Steadicam (a real moving camera, with parallax) produced stronger beta mu-ERD (sensorimotor engagement) than still or zoom; still vs zoom differ little; viewers said steadicam felt like a person walking in, "more involved". [experiment, small N, no dolly in this paper (dolly was in Heimann 2014, R)]. Takeaway: a true push-in with parallax embodies the viewer more than a digital zoom. Zoom ~ no better than still on that measure.
- Dolly vs zoom craft rule: dolly changes perspective (parallax, relative size), zoom only magnifies; zoom reads as "looking", dolly as "going". [rule-of-thumb, Brown/Mercado]
- Slow push-in: standard device to build tension/intimacy; subtle drifts (1-5%) at the climax heighten attention. [rule-of-thumb]
- Locked-off: for "satisfying/ASMR" or oddly-satisfying content the stable frame lets the viewer attend to motion, the physical event stays the star, no camera motion to confound the object's motion; also makes repeat-viewing and many-body comparison (same frame) fair. [rule-of-thumb + inference]. Preferable when: the event is the content, bodies move a lot, or comparing runs. Movement helps when: building anticipation toward a single hero event, or conveying scale. Our constraint (fixed) is fine; if relaxed, one slow real dolly in over 10-20 s (about 10-20% closer) is the safest addition (Heimann implies real parallax beats zoom). Camera shake/handheld = raw/real but conflicts with "satisfying". [inference]
- 2023 Frontiers study comparing dolly/steadicam/handheld/static on immersion and emotion exists (https://www.frontiersin.org/articles/10.3389/fnins.2023.1160843/full) - not read.

## 5. Practical product/tabletop rules (full-frame equivalent)

[rule-of-thumb; Brown, Mercado, Mascelli, product/food cinematography practice]
- Hero product: 85-135 mm, camera 30-45 deg above plane ("three-quarter/hero angle"), f/4-f/8, subject distance 0.5-1.5 m. Top-down flat-lay: 35-50 mm, camera straight above.
- Food/tabletop in motion: 50-100 mm, 20-35 deg; macro 100 mm for detail.
- Low "monument" shot: 24-35 mm, camera at 0.3-1x object height, 2-4 body-widths away, deep focus.
- Distance to fill frame: with sensor width w (mm), focal f, subject distance d, frame width at the subject = d*w/f. Want body width D = s * frame width -> d = D*f/(s*w). E.g. FF w=36 landscape-fit, f=50, D=0.1 m, s=0.4: d = 0.1*50/(0.4*36)=0.35 m (so too close for 50 mm); with f=100: 0.69 m. Define in the pipeline whether the equivalent is on the 9:16 width or on 36 mm; if width fits 36 mm, vertical FOV for 9:16 = 2 atan(32/f) (f=50: 65 deg), horizontal = 2 atan(18/f).
- Keep subjects away from aliasing/edge: bodies near frame edge on wide lenses (<28 mm) stretch.
- Light/background are outside this scope, but they interact: dark-ish seamless background isolates; texture reveals scale.

## 6. Mapping to the fitter [inference]

Replace "longest lens that covers all trajectory" with: (a) intent -> (height ratio h_cam/D, elevation, f-range, DOF); (b) choose distance so the CLIMAX/rest bounding box = target fraction s of frame width (30-50% single body, 80-90% group); (c) let the rolling-in come from off-frame if needed (partial trajectory out of frame is acceptable under a fixed camera; check owner); (d) verify max body size ratio over time (perspective ratio near/far <1.5 for comparison intents); (e) set aperture from desired DOF band in meters, not a fixed f-stop.

## 7. Intent -> camera table

Evidence: E = experimental support for the direction (component-level, weak/mixed), R = craft rule, I = inference for this project. FF-equivalent mm.

| Intent | Angle / height | Focal (FF mm) | Distance / shot size | DOF | Movement | Evidence |
|---|---|---|---|---|---|---|
| Impact / awe | Low: camera 0.3-1x body height, elevation 0-15 deg, horizon through/below body | 20-35 | close, 1.5-3 body widths; CU/MCU, body 40-60% width at climax | deep (f/8-16), foreground sharp | slow real push-in 10-20% toward climax, or locked | E(low angle, Kraft; Meyers-Levy; mixed), R(wide close) |
| Calm satisfaction | 20-35 deg, soft, stable horizon | 70-135 | MS, body 25-40% width, space around | moderate, background softly blurred, body sharp | locked-off | R, I; Heimann implies motion adds embodiment but calm wants none |
| Curiosity / puzzle | 35-60 deg or three-quarter; reveal shape clearly | 70-100 | MCU on the body, leave the rest point visible; body 40-55% | shallow-moderate (f/2.8-5.6) to isolate body | locked; optional slow drift in | R, I |
| Comparison (many bodies / A vs B) | Top-down or 45-60 deg elevation, same plane | 50-85 (long enough that near/far size ratio <1.3) | WS/MS group fills 80-90% width; equal scale | deep (everything in focus) | locked | R, I; E(clutter slows reading, Cutting & Armstrong) |
| Scale-large ("boulder") | Low, ground level, horizon through body | 24-35 (close) or 85-135 low from far | body 40-70% width; coarse background | deep; sharp background texture | locked or very slow push; slow-motion x sqrt(scale) | E(horizon/eye-height cue, DOF), R(overcrank), I |
| Scale-small / precious ("gem") | High 40-90 deg, top-down or hero angle | 85-135 (macro) | CU/ECU, body 50-80% width | shallow (f/1.8-4), blur correlated with depth | locked or slow orbit/push | E(Held 2010), R |
| Clarity / explanation | 25-40 deg elevation or true top-down, uncluttered | 50-85 | MS-WS, body >=30% width, whole path visible | deep | locked | R, I; E(size aids reading) |

## 8. Gaps and caveats

- Almost all angle/size experiments use faces/people or ads, not rolling rigid bodies. Transfer is inference.
- No peer-reviewed data on shot scale in short-form vertical video; get it by A/B on our own review room (e.g. same sim at 3 camera settings per intent) and trust owner ratings over the literature.
- Full texts not read: Kraft 1987, Meyers-Levy & Peracchio 1992, Baranowski & Hecht 2018 (PDF link given), Held 2010 beyond abstract/summary, Heimann 2019 beyond summary.
