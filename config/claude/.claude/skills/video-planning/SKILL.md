---
name: video-planning
description: Use when deciding WHAT short videos to make next - a channel, brand or series has a goal (awareness, understanding, sales) but no list of videos yet, a batch of ideas must be chosen, ratings or view numbers came back and the next batch must react to them, or someone asks which format to keep, drop or test. Triggers - 企画 / 次に何を作る / 動画の企画 / 企画表 / ネタ出し / シリーズの次 / 型 / フォーマット / 投稿計画 / 何本作る / 評価を次に活かす / content plan / what to post next / video ideas / format testing.
---

# Video planning: from the higher intent to a plan of videos

## Overview

Planning turns the **higher intent** (why videos are made at all) into a **plan**: one row per video with its purpose line, its format, the question it tests and how the answer will be read. It stops there. Seconds, counts, camera, light, material and sound belong to `video-design` and `shot-design`; writing them here pre-empts the layer that has the evidence to decide them.

Planning is one layer of `video-pipeline`, which reviews each layer's output against the layer above. This skill's output is reviewed against the higher intent (step 6).

## Input (ask once if missing; otherwise write a provisional one and mark it)

```
higher intent: who sees it / what they should feel or understand / what it should lead to (follow, visit, buy)
constraints:   brand signature and owner rules (project ledger, e.g. gomboc/brand/notes/owner_rules.md)
evidence:      ratings and comments so far; once posted, numbers per video (48 h views, retention, completion, saves, shares, follows, clicks)
format log:    formats tried and their results (create it on the first run)
```

## Procedure

1. **Read the evidence by layer.** Sort every complaint and praise into the layer that caused it:
   - planning: the idea itself (obvious, no surprise, wrong audience, does not serve the higher intent);
   - design: what was chosen to show and how (far, small, empty half, unclear intent, wrong rhythm);
   - production: the build or render failed the design (dark, weak shading, noise, sound clipping, a body leaving the frame).
   Only planning-layer evidence changes the plan directly. Design- and production-layer findings go to those layers' rules, not into new ideas. A format is not dropped for a production fault.
2. **Name the formats.** A format is a repeatable shape: the core mechanism, the structure, how the subject appears (e.g. "many bodies settle one after another on an even beat", "one body, the wait for the last stop", "A/B comparison of two objects"). List the formats in the evidence with their record: shown, good, hold, no; views and retention once posted.
3. **Map the path to the higher intent.** Write the stages a viewer passes through (e.g. stop scrolling → understand why → want one) and which stage is weakest in the evidence. A stage nothing serves is a gap.
4. **Allocate the batch.** About four in five videos use proven formats (variant: change one or two axes); about one in five tests a new format or fills a gap from step 3. Say which is which. With no proven format yet, every video is a test and the batch should cover different formats, not variants of one.
5. **Write one row per video** (template below). The purpose line names an effect on the viewer, not a technique. The question must be answerable by what the owner or the numbers will show, and the verdict line says in advance what counts as yes and no.
6. **Review the plan before handing it on.** A separate agent (not the planner) checks it against the review list below and writes `plan_review.md`: pass, or the rows to fix and why. Fix and re-review once. Only passing rows go to design.
7. **After results come in**, append to the format log: per video the format, the verdict against its own verdict line, and the layer of each complaint (step 1). Three rows of one format that fail at the planning layer retire it. Promote a test format to proven after two good results.

## Row template

```
### <n>. <working title> (<series>)
目的:     視聴者を<from>から<to>にする。(viewer: <who>)
段階:     <which stage of step 3 it serves>
型:       <format name> — proven variant (<axes changed>) | test
問い:     <the one thing this video finds out>
判定:     yes if <observable: owner ★≥4 / comment names X / retention at 3 s ≥ …>; no if <…>
根拠:     <ratings, comments, numbers this row rests on>
渡すこと: <constraints design must keep; no seconds, counts, camera, light or sound decided here>
```

## Review list (step 6)

- Does every row serve a named stage of the higher intent, and is every weak stage served?
- Is each purpose an effect on the viewer, one change per video?
- Is the proven/test split stated, and is the test share near one in five (or all tests when nothing is proven)?
- Does any row repeat a retired format or an idea the owner rejected at the planning layer?
- Is each verdict line observable and written before the result?
- Does any row decide design or production (seconds, counts, camera, material, sound)? Move it to 渡すこと as a constraint, or delete it.
- Do the owner rules hold?

## After posting begins

Feeds are judged per account and format. Start at about one post a day while looking for a format that keeps clearing a view floor, raise the pace only for a format that keeps clearing it, and change the format (not the volume) when a week stays under it. These numbers are practical defaults from organic short-form practice, not platform rules: calibrate them with your own log. A format is judged by what the higher intent needs (visits, sales), not by views alone.

## Common mistakes

| Mistake | Fix |
|---|---|
| Every complaint becomes a planning rule ("far" → avoid big scenes) | Step 1: route it to the layer that caused it |
| A batch of one-offs, none comparable | Step 2 and 4: name formats; vary one or two axes |
| Plan rows fix seconds, counts, material, sound | They are design decisions; write constraints under 渡すこと |
| The question has no verdict, so any result "teaches something" | Write yes/no before the result |
| The planner reviews its own plan | Step 6: a separate agent |
| Generic social advice (text overlays, captions, calls to action) applied to a project that forbids them | Owner rules first |
