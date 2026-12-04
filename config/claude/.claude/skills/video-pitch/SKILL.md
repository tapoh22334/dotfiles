---
name: video-pitch
description: Use when video candidates have passed the planning gate and the owner must choose which to produce before expensive production starts - long-form (30 min+), a series, or any format whose full render or review costs hours. Triggers - どれを作るか選びたい / 作る前に選ぶ / 企画を見比べる / ピッチ / コンセプト画 / サンプル動画で選ぶ / 候補を並べて / pitch cards / choose before producing / concept sample.
---

# Video pitch: the owner chooses before production

## Overview

Layer 1.5 of `video-pipeline`, between planning (1) and design (2). Planning gives rows that are *allowed*; this layer lets the owner pick the rows that are *wanted*, from evidence that looks like the finished video, at a small fraction of its cost. Without it the first time the owner sees a candidate is after hours of production.

Core rule: **everything on a card is made by the real production path** (the app, the recorder, the renderer, the real fonts). A generated image or a mock board promises something the production cannot deliver.

## Input and output

- Input: plan rows that passed `plan_review.md`. A row that failed its gate is not a candidate; it may be listed under 見送り with its reason, never as a choice.
- **Interpretation of the request** (`pitch/interpretation.md`, before any sample). When the request names techniques or materials ("white noise, Fibonacci, golden ratio, deck, rows/cols…"), they are **means**, not candidates. For each, write the effect on the viewer it is for (e.g. "Fibonacci → fluctuation and the shape of the transitions", not "show Fibonacci numbers"), then a **coverage table**: every named means × the candidates that use it. A means no candidate uses is either added or listed with a reason. In #644 every technique became its own candidate, a literal reading the owner rejected, and one named means (deck size) was used by none.
- Output in `<batch>/pitch/`:
  - `<slug>/card.md` + media, one per candidate (contract below)
  - `index.html` — the selection page (publish as an Artifact)
  - `selection.md` — the owner's picks and **a reason for every candidate not picked**

## The card (every slot required)

| Slot | What it is | Made with |
|---|---|---|
| 1 一行 | what the viewer gets, in the viewer's words (no maker philosophy) | plan row |
| 2 見つけ方 | the search words or browse shape it lives on, with the evidence the plan cited | plan row 根拠 |
| 3 時間の帯 | the macro time structure as one strip (start / changes / end, with minutes) | text or a simple SVG |
| 4 実機の静止画 | 3 stills from a real recording: the first second, the typical state, the most different moment | recorder + renderer, sample settings |
| 5 題名とサムネ | 1–2 title options + thumbnail mock, also shown at 320 px wide | real thumbnail script and fonts |
| 6 試作 | 30–60 s clip of the typical state, with sound | the production recipe at preview settings (e.g. 1080p, 1 sample) |
| 7 費用 | full production: length, machine hours (from measured s/s), owner review minutes | measured speeds |
| 8 判定線 | the plan row's verdict line, so the choice is tied to what will be measured | plan row |
| 9 音の実測 | the sample's measured sound budget against the project's limits (flips/s, the most at once, rest share, tempo regularity, how many positions sound at once) | the project's measuring script on the sample's own recording |

Cost per card should stay under ~5 % of the full production. If a sample needs new code, that code is part of the candidate's cost — say so in slot 7.

## Steps

1. List candidates (gate-passed rows only). Make one slug folder each.
2. Record one sample per candidate with the production recorder. **Measure its sound budget before rendering** and fix the recipe until it is inside the project's limits (for MA: `scripts/video/long/pace.mjs`, run by `build.mjs` after recording; limits in `.claude/skills/splitflap-video/references/character.md` N1–N6 and `references/long-form.md`). A sample over the limits is never rendered or shown. Then render at preview settings. Pull the 3 stills from the same render (stills at the settled moment, not mid-flip).
3. Make the title/thumbnail mock with the project's thumbnail script; export a 320 px copy.
4. Fill each `card.md` in the slot order above. An empty slot means the card is not ready — do not publish it.
5. Build `index.html`: one card per candidate side by side (or stacked on phone), the clip playable inline, a pick control per card (pick / maybe / no + one-line reason) that saves (use the Artifact `db` capability; load `artifact-capabilities`). Run the project's text review on Japanese text first.
6. Gate (separate agent): every card has all 9 slots, every image comes from a real render, every clip plays with sound, cost numbers trace to measured speeds, **every sample's slot 9 is inside the limits, and the coverage table holds** (each named means is used, and used for the effect the interpretation names). Checking that slots are filled is not the gate: in #644 a gate that only checked slots passed ten samples at 12–80× the flip limit. Record in `pitch_review.md`.
7. Hand over: the page link in the reply. File a `needs-human` issue only if nothing else can proceed until the owner picks.
8. When picks arrive: copy them into `selection.md` (pick + reason, and reason for each rejection), add a planning line to `feedback.md` per rejection reason, then start design (layer 2) for the picked rows only.

## Common mistakes

| Mistake | Fix |
|---|---|
| A generated or hand-drawn "concept image" | Stills from the real recorder only |
| Cutting a sample from an older, different video | Record the candidate's own recipe at preview settings |
| Showing a gate-failed row as a choice | List it under 見送り with the gate's reason |
| Recording only the pick | Every non-pick gets a reason; it feeds planning |
| Card without title/thumbnail | The thumbnail decides whether it is found; slot 5 is required |
| Full-quality render for the sample | Preview settings; the full render waits for the pick |
| Each named technique becomes one candidate | Techniques are means: write what each is for, then cover them across candidates (interpretation + coverage table) |
| The sample is judged by its loudness | Loudness is normalised later and hides a wall of clicks; measure the count and simultaneity of events (slot 9) |
| The first listener is the owner | Measure (slot 9) and have the gate agent check it before publishing |
