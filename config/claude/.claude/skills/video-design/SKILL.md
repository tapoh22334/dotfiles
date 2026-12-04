---
name: video-design
description: Use when planning a short video (vertical short, product clip, physics demo, rendered or filmed) before any shot is framed - when an idea or purpose line exists but its form, time structure, sound or the job of each element is undecided, when a series of shorts needs a consistent design, or when a video "does not land" and nobody can say which part failed. Triggers - 動画を作りたい / 動画の設計 / 映像設計 / 構成 / 見せ方 / ショートの企画 / satisfying / 気持ちいい動画 / 意図と表現 / 何を感じさせたいか / 物語のない映像 / video design / short-form plan / storyboard / satisfying video.
---

# Video design: from purpose to a designed short

## Overview

Decide what change the video makes in the viewer, then the **form** that carries it, the **time structure**, and **which channel carries what** — and only then hand camera and staging to `shot-design`. Skipping straight to "make something" is how videos end up ignoring the field's known moves.

Layers (Bordwell & Thompson, *Film Art*): what is in front of the camera (staging, light, material, motion), how it is shot, editing, sound. This skill owns form, time, channel assignment, sound and the check; `shot-design` owns camera and staging.

If the project has its own rules (craft-lab gömböc shorts: `gomboc/brand/notes/owner_rules.md` and `gomboc/brand/notes/research/R7_shot.md`), read them first. Owner rules override every default here (e.g. that project forbids slow motion, overlays, dark backgrounds and vanishing objects).

## Procedure

1. **Purpose.** Write `目的: 視聴者を…` as a change of state (from → to) and name the viewer. One video, one change.
2. **Form** (`references/forms.md`). Pick the dominant form: abstract (rhythm, shape, motion), categorical (show kinds one after another), rhetorical (claim → evidence → result), associative, or a small narrative (set-up → trouble → resolution). Most satisfying shorts are abstract or a micro-narrative of "prediction → exact fulfilment". Any second form is subordinate and has one stated job from `references/forms.md` (tempo, scale change, subjective state, theme, or a hidden layer).
3. **Core mechanism.** For satisfying/curious shorts, state the prediction the viewer forms and the moment it is fulfilled (or broken) (`references/satisfying.md`). Without a nameable prediction there is no payoff.
4. **Channels: align or split** (`shot-design` → `references/channels.md`). Simple purpose → all channels point one way. Complex purpose → two propositions, each on named channels, one dominant, baseline then deviation.
5. **Time structure** for the whole take (10–20 s typical):
   - **0–1 s, hook**: the first frame reads instantly (one subject, clean background, centre) and something is already off or about to happen; motion or sound starts at once.
   - **Baseline**: let the viewer learn the pattern (2–3 repetitions or ~3 s).
   - **Build**: raise contrast (Block) — more bodies, faster rhythm, a goal shown early (goal-gradient).
   - **Climax**: the moment the dominant proposition is most readable — the fulfilment, or the deviation at its clearest (e.g. the span when the odd one is the only thing still moving), not necessarily the final stop. At most one near-failure, before the climax begins or inside the climax span.
   - **End**: release shortly after the last event; if looping, the last frame matches frame 0.
   Draw the intensity curve and mark the climax frame; `shot-design` frames that moment.
   - **Physics-driven videos** (simulation or real objects, real time): events cannot be inserted; they follow from shape and starting conditions. Write the time structure as conditions (e.g. "the odd one still rocks ≥ 2 s after the others stop"), then search shapes and starting states by simulation until they hold. A near-failure or a rhythm break that physics does not produce is dropped, not faked.
6. **Assign every element a job.** For each channel write what it does for the purpose: camera/staging (→ `shot-design`), motion and rhythm, material and light, sound (contact vs completion sound, attack + low body + tail, sync to physical contact; when the sound must stay physical, make the completion special by isolating it — silence before it, the only sound left — not by processing). An element with no job is removed.
7. **Shot design.** Run `shot-design` with the purpose, read target, climax frame and channel assignment. For physics-driven videos, finish the simulation search of step 5 first: the framing is fitted to the motion that was actually found.
8. **Check before showing:**
   - Can someone name the prediction and the payoff after one viewing?
   - Does frame 0 read in under a second at phone size?
   - At the climax, is the dominant proposition the one change the eye is drawn to (for a discovery purpose: the only thing still moving or different, with no cue pointing at it)?
   - Does every element have a job (step 6)?
   - Do the project's owner rules hold?
9. **Validate by variants.** Make 2–3 variants that differ in one thing only (form, size, rhythm, sound), show them blind to the rater, and record which won and why. A rule earned this way is added to the project's rules, not to this skill.

## Spec (one block per video, before shot design)

```
purpose:     目的: 視聴者を…  (viewer: …)
form:        <dominant form> (+ <subordinate form>: <its job>)
mechanism:   prediction "<…>" → fulfilled/broken at <t>
channels:    aligned | split: dominant <…> on <…>; subordinate <…> on <…>
time:        hook 0–1 s <…>; baseline <…>; build <…>; climax <t or span>; end <t> (loop: yes/no)
conditions:  <physics-driven only: what the simulation must produce, e.g. odd one rocks ≥ 2 s alone; how found>
jobs:        camera/staging <…>; motion <…>; material/light <…>; sound <…>
removed:     <elements cut for having no job>
variants:    <what differs between variants, how they will be judged>
```

## Common mistakes

| Mistake | Fix |
|---|---|
| Starting from a look ("cinematic", "satisfying") instead of a viewer change | Step 1; the look follows the purpose |
| Two propositions at equal strength | Choose a dominant (what the viewer leaves with) and place it by `shot-design/references/channels.md` step 3: strongest channel to *show*; loud baseline + a lone moment to let them *discover* |
| A deviation with no baseline | Let the pattern repeat 2–3 times first |
| Payoff placed late with a slow, empty opening | Hook in the first second; show the goal early |
| Decoration that carries nothing (text, maps, extra effects) | Step 6: no job → remove |
| Applying generic "satisfying" tips that the owner already rejected | Project rules first; this skill gives defaults |
| Turning a complaint into a one-sided limit ("too dark" → a minimum brightness only) | Every rule used as a check gets a limit on the opposite side too (too bright, washed out; too strong shading, too big, cropped). A fix pushed past the other limit makes the opposite defect, and a one-sided check passes it |

## References

- `references/forms.md` — non-narrative forms, mixing forms, what embedded parts are for.
- `references/satisfying.md` — the mechanism of satisfying shorts, variants of the type, hook, retention, sound, two layers, consistency, metrics.
- `shot-design` — camera, staging, size, lens, safe zones, frame checklist; `shot-design/references/channels.md` for aligning or splitting channels.
