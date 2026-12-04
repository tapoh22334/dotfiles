# C. Vertical short-form framing and the satisfying / physics-demo genre (working note)

Tags: [experiment] measured/peer-reviewed, [platform-doc] platform-published, [practitioner] blog/creator/vendor, [inference] my own reasoning or arithmetic.
Overall evidence quality is low-to-medium: most numbers are vendor blogs. Searches mostly failed to find creator-specific camera breakdowns (see gaps).

## 1. Safe zones (1080x1920)
- No platform publishes organic-post safe zones; official numbers exist for ads only. [practitioner] https://reap.video/blog/short-form-video-safe-zones (says its figures are "not official organic-post specifications")
- Conservative cross-platform starting point: top ~15% (~288 px), bottom ~25-35% (~480-672 px), left/right ~10-15% (~108-162 px). [practitioner] reap.video (same URL). The percent figures are the article's; the pixel conversions are mine.
- Per-platform ad-spec figures quoted by a checker (unverified): TikTok top 240 / bottom 660; Reels top 269 / bottom 672; Shorts top 288 / bottom 672. [practitioner] aggregated via search result summary of https://bundle.social/tools/safe-zone-checker and similar tools. Another set: top 150, bottom 270, sides 40. Range quoted elsewhere: top 120-200, bottom 250-370, right 120-164, left 50-60. [practitioner] https://www.cloudcampaign.com/answers/social-media-video-sizes (as summarised)
- Universal central zone claimed: ~900x1400 px, or ~856x1094 px. [practitioner] search summaries (checker tools); the 856x1094 box is the strictest.
- TikTok's own ad guidance: keep captions inside safe zones so buttons do not cover them; export 1080x1920. [platform-doc] https://ads.tiktok.com/help/article/creative-best-practices , https://ads.tiktok.com/business/en/guides/video-advertising-guide
- Placement practice: faces near vertical centre with headroom; the part being touched/demoed away from the right edge; right side holds the buttons, bottom holds caption/account/audio. [practitioner] reap.video
- Instagram may crop a 4:5 region in the grid/profile view; keep key detail off the top and bottom edges. [practitioner] https://www.adamsebire.info/vertical-film-festival/9-16-tips-and-tricks/
- [inference] Since our videos have no overlays, the UI still covers pixels: the bottom ~25-35% is the worst loss. Floor action in the bottom third is the part most likely hidden by caption/handle.

## 2. Subject size, phone viewing distance, small-screen research
- Knoche, McCarthy, Sasse 2008 (MTAP 36): 72 participants rated shot acceptability for 4 content types at 240x180, 208x156, 168x126, 120x90. Acceptability depends on content and resolution; extreme long shots for football were less acceptable below 240x180; news medium shot (upper half of body) was most acceptable. [experiment] https://vbn.aau.dk/da/publications/how-low-can-you-go-the-effect-of-low-resolutions-on-shot-types-in
- The same line of work (EuroITV 2006 "A close-up on Mobile TV") reports that shots filling the screen with the subject are deemed more appropriate on mobile; producers of tailor-made mobile content mix shot types; ESPN avoids long shots on mobile. [experiment]/[practitioner] https://infoscience.epfl.ch/record/173162 (page fetch of the PDF got HTTP 429; I relied on search-result abstracts, so exact wording is unverified)
- Caveat: those resolutions (<=320x240) are far below modern phones; the effect was resolution-driven. Modern 1080p phones are not resolution-limited at this size, so the angular-size argument is the relevant one. [inference]
- Adult smartphone viewing distance: mean 36.8 +/- 6.6 cm (standing 37.4, sitting 36.1); females 34.7, males 38.2; presbyopes 39.0. Web pages 32 cm; 60-min reading 29.2 cm; children ~24 cm. [experiment] https://pmc.ncbi.nlm.nih.gov/articles/PMC8093538 (others via https://pubmed.ncbi.nlm.nih.gov/27716998/)
- Visual-angle arithmetic (assumptions: phone active width ~7 cm, 35 cm distance; TV 55" width ~122 cm at 2.5 m; cinema horizontal field ~40-50 deg): [inference]
  - Full phone width = 2*atan(3.5/35) = ~11.4 deg.
  - A 31%-of-width subject on the phone = 2.2 cm -> ~3.6 deg. At 50% -> ~5.7 deg; 70% -> ~8 deg.
  - Same 31% on a 55" TV at 2.5 m = 38 cm -> ~8.7 deg (full width ~27 deg).
  - Same 31% in cinema ~12-15 deg.
  - So a 31% object on a phone is roughly 1/2.4 of the TV angle and ~1/4 of cinema. The phone's full-width screen subtends about the same angle as a 31% object does in cinema.
- No source found giving a measured "subject fill ratio" for successful shorts. Generic advice: "fill the frame", shoot natively vertical, tall/low angles, keep action off the narrow horizontal axis. [practitioner] https://www.adamsebire.info/vertical-film-festival/9-16-tips-and-tricks/ ; https://blog.wirestock.io/post/vertical-video-guide (only via search summary). The Sebire page explicitly gives no subject-size number.
- Vertical frames are narrow: pans and fast lateral motion are disorienting; rule of thirds still applies, symmetry "lacks dynamism". [practitioner] Sebire page.

## 3. Hook / first seconds
- TikTok official: put the hook in the first 6 s, introduce the content proposition in the first 3 s; use suspense/surprise. [platform-doc] https://ads.tiktok.com/help/article/creative-best-practices (via search summary); best-performing ad length 21-34 s (ads). [platform-doc] https://ads.tiktok.com/business/en/guides/video-advertising-guide
- Decision window ~2-3 s; motion in the first 2 s claimed to lift 3-s retention up to 50% (vendor, no data shown). [practitioner] https://www.capcut.com/create/short-form-video-hooks-first-3-second-patterns ; https://dev.to/bulkdl/hook-engineering-the-science-of-the-first-3-seconds-in-short-form-video-2026-2jp9 . One creator's own 120-video test: r=0.84 between 3-s retention and performance (small, self-run). [practitioner] https://autoclip.dev/blog/viral-clip-anatomy-3-second-hook-data
- Nothing found specifically about subject size or "subject present at frame 0". [gap] [inference] A subject that is large and already in motion/about to move at frame 0 satisfies "sensory stimulation + immediate payoff"; an empty floor or tiny objects does not.
- Action Lab (physics TikTok/Shorts) structure: item shown -> viewer wants to see it crushed/tested -> reveal -> end; built-in question/answer. Shorts are mostly reposted TikToks. [practitioner] https://creatorsdigest.substack.com/p/action-lab-shorts-teaching-physics (no framing details given)

## 4. Genre camera setups (thin evidence)
Searches did not produce creator-level breakdowns for Steve Mould, Veritasium, Action Lab, Hevesh5, etc. What I could support:
- Overhead/top-down tabletop set-ups: lights and camera fixed once; hard to keep the camera truly parallel, so ceiling mount used. [practitioner] https://www.diyphotography.net/heres-what-it-looks-like-to-shoot-a-cinematic-video-with-a-94-camera/ (cooking context, weak transfer)
- Kinetic-sand/ASMR genre: clean shapes, bright saturated colour, premium camera and audio (crunch) are the traits; ultra-close macro shots of the material; fixed camera for close-ups. [practitioner] https://vice.com/en/article/9k9xm7/the-oddly-satisfying-strangely-soothing-world-of-sand-slicing-videos ; hydraulic press lineage: single dramatic act on one random object (https://blog.youtube/culture-and-trends/hydraulic-press/). Fixed-camera claim for hydraulic press is from an AI-video template page, so weak.
- Marble run / domino: build-heavy (months of prep, 606 takes for one domino chain), camera work hard mainly in tracking a marble; creators use multiple angles and reverse playback. [practitioner] search results (comments/articles; no URLs worth citing beyond https://wepresent.wetransfer.com/story/kaplamino-olivia-solon/)
- Scale cues, many-object display: no source found. [gap] [inference] Standard practice is a known reference object (hand, coin) or a ruler; for 80 bodies a top-down/high angle with a dense pile is natural, but this is not backed by a source here.

## 5. Loops and endings
- Since 2025-03-31 Shorts views count starts and replays with no minimum watch time; "engaged views" exclude loops; looping does not guarantee doubling. [practitioner] https://vidiq.com/blog/post/double-youtube-watch-time-looping-shorts (secondary; not checked against YouTube help)
- Loop craft: make the final frame mirror the opening, use only the footage needed to complete the action and return to the start state, match still frames, make audio join cleanly or omit music. [practitioner] vidiq URL above; also https://faceless.so/blog/how-to-create-a-seamless-loop-video
- One example: a loop Short went 1M -> 20M views in days (single anecdote). [practitioner] vidiq URL.
- Withholding payoff just to force a replay can feel manipulative. [practitioner] search summary of loop blogs.
- [inference] For us: settling to rest is the payoff; a loop needs the last frame (bodies at rest) to resemble frame 0 (bodies about to be dropped/rolled in), so a loop is hard unless frame 0 already shows the resting pile. A hard cut at the end is acceptable; a slow tail of stillness wastes the retention curve.

## Implications for our videos
1. Safe-zone margins (1080x1920): keep all bodies and their settling area inside x 110-970 (about 10% sides, right side the stricter, buttons) and y ~290-1250 (top 15%, bottom ~35%). That is an ~860x960 px box (strict), or use ~900x1400 (y 290-1690) if accepting some bottom-UI overlap. Prefer the strict box for the key action; background floor may extend to the edges.
2. Subject size: our 31%-of-width object is ~3.6 deg at 35 cm, vs ~8.7 deg for the same fraction on a TV. To get a TV-like ~8 deg on the phone the object needs ~70% of width; 50% (~5.7 deg) is a reasonable minimum for a hero body. Since the safe box is only ~80% of the width, hero bodies of 45-60% of the width (about 500-650 px) are the practical range.
3. Many bodies (up to 80): individual bodies will be small, so the group should fill the safe box as one mass (pile footprint ~800 px wide), with a few bodies readable at 100+ px. Do not show the empty floor.
4. Framing: shoot a tall composition: camera high/tilted so motion runs vertically (tall frame handles vertical travel better than lateral travel); avoid lateral traversal across the narrow width; keep the motion region in the central/upper-middle of the frame, away from the bottom UI band.
5. Hook at frame 0: subject already large and in view, with motion starting within the first 0.5 s; no slow setup or empty floor. State of the subject at 3 s should already be visually engaging (rolling, collision).
6. Ending: for 10-20 s clips, cut shortly after the final settle; if aiming at loops, match the last-frame composition (bodies at rest) to frame 0 or make frame 0 a resting pose the first roll starts from.
7. Caveats: no measured subject-fill data from successful shorts was found; the genre camera breakdowns are missing; the safe-zone numbers are vendor-derived. Best next step: test-upload a draft to each app and read the overlay empirically.
