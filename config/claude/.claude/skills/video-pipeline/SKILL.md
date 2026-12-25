---
name: video-pipeline
description: Use when videos are to be made end to end from a goal - planning, design, production, review and feedback as one run - or when deciding where a rating, comment or view number should be fed back, or when a batch of videos keeps failing and nobody can say at which stage. Triggers - 動画を自動で作る / 企画から制作まで / パイプライン / 一貫して / 層ごとのレビュー / 評価をどこに戻す / どこで失敗した / video pipeline / end-to-end video / feedback loop.
---

# Video pipeline: layers, gates and feedback

## Overview

Videos are made in layers. Each layer turns the intent of the layer above into a more concrete output, and each output passes a **gate** that checks it against that intent before the next layer starts (a V-model: the review of a layer looks up, not sideways). Owner ratings and, after posting, view numbers come back at the bottom and are **routed to the layer that caused them**. Without the routing, every complaint lands in one rules list and the same idea fails again with better lighting.

The owner is needed at three points: the higher intent at the top, the selection of candidates (layer 1.5) before expensive production, and the review room at the bottom. Everything between is run by agents; every gate review is done by an agent that did not produce what it reviews.

## Layers

| Layer | Skill | Input | Output | Gate (separate agent) | Gate record |
|---|---|---|---|---|---|
| 0 Intent | owner | — | higher intent: who / what they feel or understand / what it leads to | — | `intent.md` |
| 0.5 Research | research agents (see "Research") | higher intent, the medium, the format family | two documents: a general survey (where and how such videos are found and watched, their conventions, numbers) and an expression study of the domain (theory, criticism and research on what this kind of picture and sound does) — each ending in implications for planning | sources typed primary/secondary, fact separated from inference, no invented numbers, implications trace to sources | `research_review.md` |
| 1 Planning | `video-planning` | higher intent, evidence, format log | plan rows: purpose, format, question, verdict line | `video-planning` review list | `plan_review.md` |
| 1.5 Selection | `video-pitch` | gate-passed plan rows (required for long-form and any format whose production costs hours; optional otherwise) | one pitch card per row (real stills, time strip, title/thumbnail mock, 30–60 s sample, cost) + selection page | every card slot filled from the real production path | `pitch/pitch_review.md`, `pitch/selection.md` |
| 2 Design | `video-design` → `shot-design` | one plan row | design sheet (form, time, channels, jobs, camera, staging) | every element serves the purpose; frame checks on the projection; predicted owner rating | `design_review.md` |
| 3 Production | project skill (below) | design sheet | rendered video | render matches the design's 確かめ方 frame by frame; automatic checks with both lower and upper limits (too dark / too bright, too weak / too strong shading, too small / cropped); predicted owner rating | `production_review.md` |
| 4 Owner | review room | video + purpose line | rating, comments | — | ratings db |
| 5 Audience | after posting | video | views, retention, completion, saves, shares, follows, clicks | — | format log |

Gate rules:
- A gate passes or names what to fix. One revision, one re-review; a second fail goes back one layer (production → design, design → planning) or the row is dropped with a line why. Do not show a video that failed its gate unless it tests a question the rules cannot answer, and say so on the item.
- No layer starts without the gate record of the layer above. The review room accepts no item without its production review (`<batch>/review/<job>.md`; `room_add.py` refuses the batch otherwise).
- The gate reviewer reads the output and the intent above it, not the producer's reasoning.
- These gates do not replace the screen review of `design-lenses` (type `video`). Run it on a low-resolution test render plus a few final-quality frames before the final render starts; its 厚さを選ぶ table decides how many reviewers.

## Feedback routing (after layers 4 and 5)

For every comment, every miss between a predicted and an actual rating, and every format result, write one line in `feedback.md` of the batch:

```
<video> | <the defect or praise, one only> | layer: planning|design|production|gate | status: hypothesis|confirmed (<videos>)|covered (<rule>) | action
```

Deciding the line, in this order:
1. **One defect per line.** A comment with two defects (far *and* bad colour) is two lines. One defect has exactly one layer.
2. **Covered already?** If a rule or check dated before the video was made already forbids it (a rule written because of this very video does not count), it is not a new rule: status `covered`, layer `gate` (the gate that let it through failed), action = fix that gate's check or the reviewer's instructions.
3. **Layer = the first output that already showed it.** Plan row implies it → planning; design sheet or projection preview already shows it (a camera move, a colour change, the framing) → design; only the render shows it → production.
4. **Status.** Seen in one video → `hypothesis`: logged, not applied; the next batch tests it. The same defect seen in two or more videos (this batch or the log) → `confirmed`; grouping different defects under a broader name to reach two does not count. Only `confirmed` and `covered` lines change a ledger, a threshold or a format.

Where applied lines go:

| Layer | Typical evidence | Where it goes |
|---|---|---|
| Planning | obvious, no surprise, does not serve the goal, wrong audience, "the idea is very good" | format log; retire or promote formats (`video-planning` step 7) |
| Design | far, small, empty half, unclear what to look at, rhythm, sound design | project rules ledger under the design heading; a threshold for the design gate |
| Production | dark, weak shading, washed-out colour, noise, clipping sound, a body cut off | automatic check thresholds (with both limits) and renderer defaults; re-make the affected videos |
| Gate reviewer | predicted rating far from the owner's | reviewer calibration cases; three misses in a batch → revise the reviewer's instructions |

Five-whys when the same layer fails three times in a batch.

## Research (layer 0.5)

Planning from taste alone repeats what the planner already knows. Before the first batch of a **new format family** (first shorts, first long-form, a new platform, a new domain), and whenever planning keeps failing at the planning layer, run two research tasks in parallel, each by its own agent:

- **General survey**: the market the video enters — genres and their leading examples with numbers (views, length, date, title and thumbnail pattern), how viewers find them (search, browse, suggested, TV), platform policy, lead-in paths to the goal (links, channel, on-screen name), and the empty spots competitors leave.
- **Expression study of the domain**: what theory, criticism and research say about this kind of picture and sound — e.g. for long ambient video: ambient video theory (Bizzocchi), Eno's ambient, slow TV, attention research (soft fascination, the changing-state effect of background sound), macro time structure; for the medium itself: its history and what it means to people. The study ends in design rules (marked as inference where they apply findings) and implications for planning.

Both go to the project's research folder (e.g. `docs/research/`) before planning starts; the planner cites them in each row's 根拠. A research document that only gathers tips with no sources fails the gate. Do not redo a study that exists: read it and research only what it does not cover (a long-form study builds on a short-form one, it does not repeat it).

## Long-form videos (30 min and longer)

The layers and gates stay the same; what changes:

- **Planning** weighs how the video is found (search terms with demand, length conventions of the genre) as heavily as what it shows, and a row's verdict line uses audience numbers (impressions, average view duration, link clicks), since the owner cannot rate an hour by feel.
- **Design** writes the macro time structure: what changes over minutes and tens of minutes, how it starts in the first seconds, how it ends, and what may never happen (a sudden event that pulls attention).
- **Production gate** cannot watch everything. It combines automatic checks over the whole file (length, size, loudness with both limits, the longest silence, render seams) with sampled stills and listening spots chosen in advance by the design (the start, each change of layer, seams, the end). A pilot of a few minutes passes the gate before the full render.
- **Owner review** is sampled too: give the owner the spots to watch, with their times.

## Running a batch

1. Write or re-read `intent.md`. If the owner gave no higher intent, write a provisional one and mark it. If the format family has no research yet, run layer 0.5 first.
2. Planning (layer 1) for the batch; gate. For long-form or other expensive formats, then selection (layer 1.5, `video-pitch`): only picked rows go on.
3. Per passing row: design (layer 2); gate. Rows run in parallel; each gets its own folder.
4. Production (layer 3): queue renders, then wait with a watcher that wakes the run when they finish or stall; do not poll. Gate on the rendered video.
5. Review room: add the passing videos with their purpose line; run the project's text review first.
6. When ratings arrive: route (above), apply each line to its layer, then plan the next batch from the updated evidence.

Batch folder: `<work>/<batch>/intent.md, plan.md, plan_review.md, pitch/, feedback.md, <slug>/design.md, design_review.md, production_review.md`.

## Project skills (layer 3 and the project rules)

| Project | Production skill | Rules ledger |
|---|---|---|
| craft-lab gomboc brand shorts | `gomboc-brand-video` (build, checks, farm, review room) | `gomboc/brand/notes/owner_rules.md` |
| ma-splitflap board videos (shorts and long-form) | `splitflap-video` (repo `.claude/skills/`; long-form: `references/long-form.md`, `scripts/video/long/build.mjs`) | `splitflap-video/references/project-rules.md`; research in `docs/research/` |

A new project adds a row: its production skill must give a rendered or filmed video and automatic checks; the gates and routing above stay the same.

## Common mistakes

| Mistake | Fix |
|---|---|
| Every owner comment added to one rules list | Route by layer; production faults do not retire ideas |
| A rule written from one video's comment ("keep the body centred") | Status `hypothesis` until a second video shows it |
| One defect sent to two layers "to be safe" | The first output that showed it owns it |
| A new rule for something an old rule already forbids | Status `covered`: fix the gate that let it through |
| The producer reviews its own output | Separate agent per gate |
| Gates check only lower limits (not too dark) | Every look check has both limits; over-correction is a defect too |
| Waiting on renders by polling | Watcher that wakes the run on done, dead or stalled |
| A failed gate shown anyway "to see" | Revise once, then go back a layer or drop |
