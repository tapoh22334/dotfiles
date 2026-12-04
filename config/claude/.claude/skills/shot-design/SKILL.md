---
name: shot-design
description: Use when deciding or reviewing where the camera goes and how subjects are arranged in a short video of objects (product, tabletop, physics demo, rendered 3D), when an auto-camera or fitter chooses the framing, or when someone says the subject looks small, far, cramped, lost, or badly placed. Triggers - 構図 / カメラ / 撮り方 / 画角 / アングル / 被写体が小さい / 遠い / 引きすぎ / 寄り / 配置 / 並べ方 / 余白 / レンズ / 焦点距離 / 被写界深度 / ショット設計 / shot design / framing / composition / camera angle / subject too small / staging.
---

# Shot design: from purpose to camera spec

## Overview

A shot exists to make the viewer read one thing at one moment. Design that moment first, then stage the subjects so one frame serves it, then place the camera, and only then pick the lens. A fitter that "keeps everything in frame" answers a different question (what fits) and makes subjects small.

**Stance.** This skill assumes a realist shot: one fixed camera, one continuous take, real time (Bazin's tradition — long take, deep focus, meaning left to the viewer), not montage that builds meaning by collision between shots. Meaning therefore comes from what is in the frame and how it changes over time: staging, motion, the camera's single position, and channels set against each other *within* the take. If a project allows cuts or camera moves, the procedure still holds per shot, but the editing layer is out of scope here.

This skill is the camera-and-staging layer. Whole-video form (abstract, categorical…), time structure and sound are decided by `video-design`, which calls this skill; use it first when the video itself is not yet designed.

Numbers below are **defaults to test**, not laws. A project reference or the owner's own ratings override them. Evidence and sources: `references/evidence.md`.

## When to use

- Before building or re-framing any shot of objects; when writing a brief for a render or a shoot.
- When an automatic camera chooses framing (it usually maximises coverage, not legibility).
- When reviewing stills or a storyboard, or when feedback says small / far / cramped / unclear.
- Not for lighting design, sound, or editing rhythm (only where they change legibility).

If the project has its own reference (craft-lab gömböc videos: `gomboc/brand/notes/research/R7_shot.md`), read it first; its rules and rulings win.

## Procedure

1. **Read the purpose** into three items: the viewer's change of state; the intent row (`references/intent-table.md`, one primary); the **read target** — the one visible thing that carries the purpose (a shape, a rocking decay, a difference between A and B, a pattern, a size).
   - **Align or split the channels** (`references/channels.md`). If the purpose is one proposition ("feel calm", "gasp"), point every channel the same way (camera, staging, motion, light/colour, sound). If it holds two propositions that pull against each other ("looks about to fail, yet it rights itself"; "all the same, except one"), write both, give each to specific channels, name the **dominant** one (the proposition the viewer must leave with) and the subordinate one, place them by `references/channels.md` step 3 (a *show* purpose puts the dominant on the strongest channel; a *discovery* purpose makes the baseline loud and gives the small deviation a moment alone), and plan a **baseline then deviation** in time. Record the assignment in the spec (`channels:` line). The intent row follows the dominant proposition.
2. **Fix the climax**: the frame where the purpose lands, and the climax window (about 1 s before it to the end). With several subjects the window starts 1 s before the *first* decisive event and runs to the last stop; if that is within 1 s of the start, the window is the whole take. When the climax is a span, the window starts 1 s before the span begins, and the checklist's C still is the frame inside the span where the dominant is clearest (e.g. the first frame where only the odd one still moves). The climax is where the dominant proposition is most readable, which may be a span (the odd one rocking alone), not the last stop. Design everything backward from this window; the highest, lowest and sideways extremes of motion inside it (a drop, a bounce, a tilted start rolling sideways) must fit too.
3. **Stage before camera.** Choose a pattern from `references/staging-patterns.md` by body count and "equals or one hero". Count across the frame: **when subjects are compared one by one, never more than 3 side by side; 4 equals go 2×2, 5–12 into two rows or a depth column.** Ensembles (9+, read as a mass) use grids of any width; the per-body floor of their row applies instead. If the purpose is to let the viewer *discover* an odd one, do not give it space, a gap or a special position (patterns for "one hero" are for showing). Decide rest positions, then travel direction (toward the camera, along depth = the tall axis of 9:16), then run length. A long path is fixed here, by restaging — never later by a wider lens. If the purpose compares *timing* (who stops first), directions may be made the same; give each subject its own lane with pitch ≥ subject width + its sideways wander.
4. **Size target** for the read target at the climax (intent table). Single main subject: 45–55% of frame width unless its intent row gives another range (impact and scale rows run larger), floor 40% always. The 40% floor is for a single main subject only; compared subjects and ensembles use their row's per-body range. If compared subjects must be larger than their row allows, use a sequential lane (one at a time), not a wider row. Size is a floor condition: below it the purpose is not read; above it size alone buys little.
5. **Camera position from the intent**: elevation from the row. If a stopping subject is hidden at its stop, first change the staging (gaps, rows, directions); then raise in 5° steps within the row's range; leave the range only as a last resort, written in `given_up`. Raising elevation spreads rows apart on screen and lowering it packs them; after setting it, re-check the empty-band and near/far items (rows deeper apart → longer distance and lens to keep the ratio). Distance in subject widths from the row (near = strong perspective, far = equal sizes); if the run toward the camera is longer than the distance allows (the subject would pass the camera's near limit or the near/far ratio exceeds the row's), move the camera back and lengthen the lens — same size, flatter. Position sets the feeling; the lens only crops.
6. **Lens from size and distance**: `focal = sensor_width · size_fraction · distance / subject_width` (state the sensor convention; `references/optics.md`). Too long a lens → move closer; very short → move back.
7. **Place the frame**: main contact point 55–65% from the top, near the centre (for a *discovery* purpose this is the group's centre, not the odd one's: the odd one stays in its ordinary slot, off-centre) (rule of thirds is not supported for single objects); headroom 15–30% above the top subject; must-read content inside the safe zone (`references/vertical-shortform.md`). If the horizon is in frame, place it 25–40% from the top and design the background above it.
8. **Entry and first frame**: frame 0 is never an empty floor; subjects may enter across an edge only in continuous motion (rolling in, falling in), never leave; main subject fully in frame by 1 s; every stopping subject fully in frame 0.5 s before its stop.
9. **Depth of field, floor, background**: deep by default, every stopping subject sharp; shallow only for "small and precious" and with all stops in the sharp zone. Floor grain/grid in round units at the presented scale. Subject vs floor clearly different in luminance.
10. **Resolve conflicts by priority** and write down what was given up:
    1. hard project rules (e.g. fixed camera, real time, nothing vanishes)
    2. the read target is legible at the climax (size floor, unoccluded, contrast)
    3. every stop in frame, sharp, unoccluded
    4. motivated entry, non-empty first frame
    5. safe zone
    6. feeling levers (elevation, perspective, DOF)
    7. balance, headroom, beauty

    Path too long for the size → restage the path. Low angle occludes → restage, then raise elevation, before shrinking. Many subjects plus a size target → rows or a depth column, or fewer subjects, before a wider view. If the size floor still cannot be met by arithmetic (e.g. 4 across), the layout is wrong — change the pattern, do not lower the floor.
11. **Render three stills** (first frame, climax, last frame) and run the checklist. If items 1–4 fail, go back to step 3, not step 6.

## Spec format (write one per shot)

```
purpose:       <verbatim purpose line>
intent:        <intent row> (+ secondary)
read_target:   <one noun phrase>
channels:      aligned | split: dominant <proposition> on <channels>; subordinate <proposition> on <channels>; baseline <frames>, deviation at <frame>
climax:        frame N (= <event>) | span N1..N2 (C still = frame N), window from 1 s before .. end
size_target:   main width 0.50 at climax (floor 0.40) | group width 0.85
placement:     main contact point x 0.10, 60% from top; headroom 0.20
staging:       <pattern>, rest positions, travel direction, gaps (in subject widths)
elevation:     25°   camera height: <m> (= <n> subject heights)
distance:      <m> (= <n> subject widths)   near/far size ratio <r>
lens:          <mm> (<sensor convention>; full-frame portrait equiv. <mm>)
dof:           deep; sharp zone <m>..<m>
floor/bg:      grid cell <m>; horizon out of frame | at <n>% from top, background <...>
entry/exit:    frame 0 shows <...>; <subject> enters from <edge>, fully in frame at <t>; no exits
safe_zone:     must-read inside safe zone: yes/no
given_up:      <what was sacrificed in step 10, and for what>
```

## Frame review checklist

On first frame (F0), climax (C), last frame (L):

1. **Read target** (C): someone who has not read the purpose names it from the still at phone size (view at 270×480).
2. **Size** (C): main width ≥ row floor (single subject never < 0.40; ensemble group ≥ 0.85). Visual angle on a phone ≈ 11.4° × width fraction.
3. **First look** (C): the strongest contrast or motion in frame is the read target, not floor, horizon or a prop. For a discovery span, C must be a frame where the odd one is the only thing still moving (or otherwise the only change).
4. **Stops visible** (C, L): every stopping subject fully in frame and not overlapped > 10% at its stop.
5. **Gaps** (L): neighbours 0.3–1.0 subject widths apart when compared; never < 0.15.
6. **Safe zone** (C, L): must-read content (contact points at rest, the compared difference) inside it; travel before the stop may pass through the outer tiers.
7. **Empty bands** (L): no horizontal band > 20% of the height with nothing in it (subject, path, shadow), except the headroom. The bottom UI band is not an exemption: resting outlines may go down to 12% from the bottom (safe-zone tiers), so fill it with near subjects, their paths or the floor close to them.
8. **First frame** (F0): not empty; main subject fully in by 1 s; nothing leaves later; every subject, including its sideways travel from a tilted start before the climax window, stays inside the side margins.
9. **Elevation** (meta): the lowest in the row's range that satisfies item 4 and item 7 (raising it to close an empty band is allowed); > 45° has a written reason.
10. **Scale ratio** (measured at the rest positions, not during travel — growth while approaching is intended): near/far size ratio within the row's limit — ≤ 1.15 when size or distance itself is compared, ≤ 1.25 when equals stand in rows or a depth column and timing or shape is compared, ≤ 1.5 for ensembles.
11. **Background and light**: not dark; subject/floor clearly separated; horizon does not cut the read target's key edge.
12. **Balance** (L): a single subject rests within ±25% of the centre, with the travelled side keeping the larger space.

## Common mistakes

| Mistake | Fix |
|---|---|
| Frame sized so the whole path of every subject fits on every frame | Fit the climax window; restage the path along depth; allow motivated entry |
| "Close" achieved by zooming or pushing in during the take | Be close from frame 0; a moving camera reads as amateur when the project forbids it |
| Subjects spread side by side across a vertical frame | Depth column or two rows with a longer lens; side by side only for 2–3 equals |
| Lens chosen first, position as a consequence | Position (elevation, distance) from intent; lens only crops to the size target |
| Rule of thirds applied to a single object | Centre-ish; balance against the travel line |
| Empty floor kept as a "margin" | Fill with the subject, its path or its shadow, or move the camera |
| Shallow focus for a cinematic look | It reads as "miniature" and hides stops; deep unless small/precious is the purpose |
| One global size percentage for every shot | Size the read target; a difference or a pattern needs a different size than a body |

## References

- `references/channels.md` — aligning vs splitting channels, dominant/subordinate, baseline→deviation, Block's contrast/affinity and intensity curve, examples for object videos.
- `references/intent-table.md` — the eight intent rows with size, elevation, lens/distance, DOF, staging.
- `references/staging-patterns.md` — ten arrangements for several subjects.
- `references/optics.md` — lens conventions, the size→lens formula, horizon condition, phone visual angle.
- `references/vertical-shortform.md` — safe zones (low-quality evidence), phone viewing, first frame.
- `references/evidence.md` — principles with evidence level; what is *not* supported.
- `references/notes/` — the full research notes A–F with sources.
